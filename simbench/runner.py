"""Build two images, run one Harbor trial, collect the file even after a timeout."""
import asyncio
import json
import os
import shutil
import subprocess
import tempfile
import traceback
from datetime import UTC, datetime
from pathlib import Path
import toml
import yaml
from harbor.job import Job
from harbor.models.job.config import JobConfig
from harbor.models.trial.config import AgentConfig, EnvironmentConfig, TaskConfig, VerifierConfig
from simbench.core import ROOT, STORE, prompt, questions
from simbench.scoring import array, oracle, reference, score


def build_image(context, filename, tag):
    built = subprocess.run(['docker', 'build', '-q', '-f', str(ROOT / 'sandbox' / filename),
                            '-t', tag, str(context)], capture_output=True, text=True)
    if built.returncode:
        raise RuntimeError(built.stdout + built.stderr)


def build_world_image(tag='simbench-world:pilot', health_only=False):
    with tempfile.TemporaryDirectory(prefix='simbench-world-') as directory:
        context = Path(directory)
        shutil.copy(ROOT / 'sandbox/world.py', context / 'world.py')
        if health_only:
            for package in ('simbench', 'worlds'):
                (context / package).mkdir()
                shutil.copy(ROOT / package / '__init__.py', context / package)
            shutil.copy(ROOT / 'simbench/core.py', context / 'simbench')
        else:
            for package in ('simbench', 'worlds'):
                shutil.copytree(ROOT / package, context / package,
                                ignore=shutil.ignore_patterns('__pycache__', 'viz*.py'))
        excluded = ['__pycache__', '*.md', '*.csv']
        if health_only:
            excluded.append('boxinggym')
        shutil.copytree(ROOT / 'experiments', context / 'experiments',
                        ignore=shutil.ignore_patterns(*excluded))
        build_image(context, 'World.Dockerfile', tag)


def build_images(image_tag='pilot'):
    with tempfile.TemporaryDirectory(prefix='simbench-agent-') as directory:
        context = Path(directory)
        for name in ['network.py', 'probe.py', 'run_model.py']:
            shutil.copy(ROOT / 'sandbox' / name, context / name)
        build_image(context, 'Dockerfile', f'simbench-agent:{image_tag}')
    build_world_image(f'simbench-world:{image_tag}')


def claude(cfg):
    return cfg['model'].startswith('anthropic/')


def build_claude_image():
    # A separate tag, so runs with the Codex agent keep the image they always had.
    built = subprocess.run(['docker', 'build', '-q', '-t', 'simbench-agent-claude:pilot', '-'],
                           input=(ROOT / 'sandbox/Claude.Dockerfile').read_text(), capture_output=True, text=True)
    if built.returncode:
        raise RuntimeError(built.stdout + built.stderr)


def bundle(task, w, budget, cfg, public, truth=0):
    (task / 'environment').mkdir(parents=True)
    (task / 'tests').mkdir()
    (task / 'tests/test.sh').write_text('#!/bin/sh\nexit 0\n')
    (task / 'instruction.md').write_text(public)
    image_tag = cfg.get('image_tag', 'pilot')
    image = 'simbench-agent-claude:pilot' if claude(cfg) else f'simbench-agent:{image_tag}'
    hosts = ['api.anthropic.com'] if claude(cfg) else cfg['allowed_hosts']
    (task / 'task.toml').write_text(toml.dumps({
        'agent': {'timeout_sec': cfg['timeout'], 'user': 'node'},
        'environment': {'docker_image': image, 'cpus': cfg['cpus'],
                        'memory_mb': cfg['memory'], 'network_mode': 'allowlist',
                        'allowed_hosts': hosts}}))
    secure = {'init': True, 'cap_drop': ['ALL'], 'security_opt': ['no-new-privileges:true'],
              'pids_limit': 256}
    services = {
        'main': {**secure, 'image': image, 'user': 'root', 'networks': ['sealed'],
                 'command': ['python3', '/opt/simbench/network.py', 'lock', 'proxy', 'world'],
                 'cap_add': ['CHOWN', 'DAC_OVERRIDE', 'FOWNER', 'SETUID', 'SETGID', 'NET_ADMIN'],
                 'depends_on': {'proxy': {'condition': 'service_started'},
                                'world': {'condition': 'service_healthy'}},
                 'environment': {'HTTPS_PROXY': 'http://proxy:8080', 'HTTP_PROXY': 'http://proxy:8080',
                                 'ALL_PROXY': 'http://proxy:8080', 'NO_PROXY': 'localhost,127.0.0.1,world'}},
        'proxy': {**secure, 'image': f'simbench-agent:{image_tag}', 'networks': ['sealed', 'egress'],
                  'command': ['python3', '-I', '/opt/simbench/network.py', 'proxy'],
                  'environment': {'SIMBENCH_ALLOWED_HOSTS': json.dumps(hosts)}},
        'world': {**secure, 'image': f'simbench-world:{image_tag}', 'networks': ['sealed'], 'read_only': True,
                  'tmpfs': ['/logs:uid=1000,gid=1000,size=16m', '/tmp:size=16m'],
                  'mem_limit': '512m', 'cpus': 1,
                  'environment': {'WORLD': w.__name__.split('.')[-1], 'BUDGET': str(budget),
                                  'TRUTH': str(truth), 'REPLICATES': str(cfg['replicates'])},
                  'healthcheck': {'test': ['CMD', 'python', '-c',
                     "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8081/status')"],
                     'interval': '1s', 'timeout': '2s', 'retries': 30}},
    }
    if is_health(w):
        # Starsim, pandas and numba need more memory, writable caches and a longer start (import + JIT).
        services['world'].update({'mem_limit': '1536m', 'tmpfs': ['/logs:uid=1000,gid=1000,size=16m',
                                                                  '/tmp:uid=1000,gid=1000,size=256m']})
        services['world']['healthcheck']['retries'] = 180
    (task / 'environment/docker-compose.yaml').write_text(yaml.safe_dump({
        'services': services, 'networks': {'sealed': {'internal': True}, 'egress': {}}}))


async def run(w, budget, cfg, truth=0):
    common = {'reasoning_effort': cfg['effort'], 'disable_web_search': True}
    if claude(cfg):
        # The subscription token from `claude setup-token`, read from the environment and never stored.
        if not os.environ.get('CLAUDE_CODE_OAUTH_TOKEN'):
            raise RuntimeError('Missing login: set CLAUDE_CODE_OAUTH_TOKEN (from claude setup-token)')
        agent = dict(import_path='simbench.runtime:DiscoveryClaude',
                     env={'CLAUDE_CODE_OAUTH_TOKEN': os.environ['CLAUDE_CODE_OAUTH_TOKEN'], 'CLAUDE_FORCE_OAUTH': 'true'},
                     kwargs={**common, 'version': '2.1.322', 'disallowed_tools': 'Agent,Task'})
    else:
        auth = Path(os.environ.get('CODEX_AUTH_JSON_PATH',
                    Path(os.environ.get('CODEX_HOME', Path.home() / '.codex')) / 'auth.json'))
        if not auth.is_file():
            raise RuntimeError(f'Missing login: {auth}; run codex login')
        agent = dict(import_path='simbench.runtime:DiscoveryCodex',
                     env={'CODEX_AUTH_JSON_PATH': str(auth), 'CODEX_FORCE_AUTH_JSON': 'true'},
                     kwargs={**common, 'version': '0.169.1'})
    labour, health = is_labour(w), is_health(w)
    experiment = getattr(w, 'EXPERIMENT', None)
    if labour:
        from simbench import labour as family
        budget = int(family.CAP)
    if health:
        from experiments.covasim import health as family
    stamp = datetime.now(UTC).strftime('%Y%m%dT%H%M%S%f')
    dest = STORE / f'{w.__name__.split(".")[-1]}-t{truth}-b{budget}-{stamp}'
    dest.mkdir(parents=True)
    if labour:
        public = family.prompt(w, cfg['timeout'])
    elif health:
        public = family.prompt(w, budget, cfg['timeout'])
    elif experiment is not None:
        if not 0 <= budget <= experiment.cap:
            raise ValueError(f'Budget must be between 0 and {experiment.cap}')
        public = experiment.prompt(budget, cfg['timeout'])
    else:
        public = prompt(w, budget, cfg['timeout'])
    (dest / 'prompt.txt').write_text(public)
    with tempfile.TemporaryDirectory(prefix='simbench-trial-') as directory:
        tmp = Path(directory)
        qfile = tmp / 'questions.json'
        qfile.write_text(json.dumps({} if health or experiment is not None else questions(w)))
        if labour:
            # Public data goes to /app; hidden policies only reach the container after pilots close.
            (tmp / 'public').mkdir()
            for name, text in family.public_files(w).items():
                (tmp / 'public' / name).write_text(text)
            (tmp / 'hidden.json').write_text(json.dumps(
                {f'q{i}': family.public(q) for i, q in enumerate(w.QUESTIONS)}))
            agent['kwargs'].update(public_dir=str(tmp / 'public'), hidden_file=str(tmp / 'hidden.json'))
        if health:
            # Public data goes to /app; the policy file is collected after pilots close and graded here.
            (tmp / 'public').mkdir()
            for name, text in family.public_files(w).items():
                (tmp / 'public' / name).write_text(text)
            agent['kwargs'].update(public_dir=str(tmp / 'public'), deliverable='/app/work/policy.json')
        task = tmp / 'task'
        bundle(task, w, budget, cfg, public, truth)
        job = await Job.create(JobConfig(
            job_name='pilot', jobs_dir=tmp / 'harbor', n_concurrent_trials=1, n_attempts=1, quiet=True,
            agents=[AgentConfig(import_path=agent['import_path'], model_name=cfg['model'], env=agent['env'],
                                kwargs={**agent['kwargs'], 'questions_file': str(qfile)})],
            tasks=[TaskConfig(path=task)],
            environment=EnvironmentConfig(import_path='simbench.runtime:RestrictedDocker', delete=True,
                                          kwargs={'auto_mounting': False}),
            verifier=VerifierConfig(disable=True)))
        try:
            result = await job.run()
        except Exception:
            detail = traceback.format_exc()
            (dest / 'transcript.txt').write_text(detail)
            raise RuntimeError(detail) from None
        error = result.trial_results[0].exception_info
        timed_out = bool(error and 'timeout' in (error.exception_type + error.exception_message).lower())
        for name in ['predictions.json', 'policy.json', 'probes.jsonl', 'model_run.txt']:
            matches = list((tmp / 'harbor').rglob(name))
            if matches:
                shutil.copy(matches[0], dest / name)
        transcripts = list((tmp / 'harbor').rglob('claude-code.txt' if claude(cfg) else 'codex.txt'))
        (dest / 'transcript.txt').write_text('\n'.join(p.read_text() for p in transcripts))
        if error and not timed_out:
            raise RuntimeError(f'{error.exception_type}: {error.exception_message}')
        if not health and not (dest / 'predictions.json').exists():
            detail = str(error) if error else (dest / 'transcript.txt').read_text()[-6000:]
            raise RuntimeError(f'No predictions.json collected: {detail}')
    # Scoring is slow CPU work; a thread keeps other parallel runs responsive.
    scores = await asyncio.to_thread(grade, w, budget, cfg, dest, timed_out, truth)
    (dest / 'score.json').write_text(json.dumps(scores, indent=2))
    return scores


def is_labour(w):
    return getattr(w, 'FAMILY', None) == 'labour'


def is_health(w):
    return getattr(w, 'FAMILY', None) == 'health'


def grade(w, budget, cfg, dest, timed_out, truth=0):
    if is_labour(w):
        from simbench import labour
        return labour.grade(w, cfg, dest, timed_out)
    if is_health(w):
        from experiments.covasim import health
        return health.grade(w, cfg, dest, timed_out, budget)
    if hasattr(w, 'EXPERIMENT'):
        from simbench import decisions
        return decisions.grade(w, budget, cfg, dest, timed_out, truth)
    probes = [json.loads(line) for line in (dest / 'probes.jsonl').read_text().splitlines()] if (dest / 'probes.jsonl').exists() else []
    ref = reference(w, max(cfg['budgets']), truth)
    scores = score(w, array(w, json.loads((dest / 'predictions.json').read_text())), ref)
    scores.update(world=w.__name__.split('.')[-1], budget=budget, truth=truth, run=dest.name, probes=len(probes), timed_out=timed_out,
                  oracle=score(w, oracle(w, probes), ref)['overall'],
                  model=cfg['model'], effort=cfg['effort'])
    return scores
