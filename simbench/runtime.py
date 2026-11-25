"""Minimal Harbor adapters for the fixed isolated Compose topology."""
from pathlib import Path
from harbor.agents.installed.claude_code import ClaudeCode, ClaudeCodeOptions
from harbor.agents.installed.codex import Codex, CodexOptions
from harbor.environments.docker.docker import DockerEnvironment


class RestrictedDocker(DockerEnvironment):
    @staticmethod
    def _requires_egress_control(*args, **kwargs):
        return False  # The root-owned routes and inference proxy enforce the policy.

    @property
    def capabilities(self):
        return super().capabilities.model_copy(update={'disable_internet': True,
            'network_allowlist': True, 'network_allowlist_hostnames': True})

    async def _apply_network_policy(self, network_policy):
        if network_policy != self.network_policy:
            raise RuntimeError('Network policy is fixed at creation')

    async def stop(self, delete):
        dest = self.trial_paths.log_path.parent
        try:
            result = await self.service_exec('cat /logs/probes.jsonl', service='world', user='1000')
            if result.return_code:
                raise RuntimeError(result.stderr)
            (dest / 'probes.jsonl').write_text(result.stdout or '')
        finally:
            await super().stop(delete)


class Options(CodexOptions):
    questions_file: str
    public_dir: str | None = None
    hidden_file: str | None = None
    deliverable: str | None = None


class ClaudeOptions(ClaudeCodeOptions):
    questions_file: str
    public_dir: str | None = None
    hidden_file: str | None = None
    deliverable: str | None = None


# Kill the agent's leftover processes but not the container's keep-alive (`sleep infinity`, child of init).
STOP_AGENT = ("for p in $(pgrep -u node); do [ \"$p\" = \"$$\" ] && continue; "
              "[ \"$(tr '\\0' ' ' < /proc/$p/cmdline 2>/dev/null)\" = 'sleep infinity ' ] && "
              "[ \"$(cut -d' ' -f4 /proc/$p/stat 2>/dev/null)\" = 1 ] && continue; "
              "kill -9 $p 2>/dev/null; done; true")
CLOSE = ("python3 -c \"import urllib.request as u; u.build_opener(u.ProxyHandler({})).open("
         "u.Request('http://world:8081/close', data=b'{}'), timeout=30)\"")


class Discovery:
    """Hand the agent its questions and collect its predictions, whichever CLI runs it."""

    def __init__(self, *args, questions_file, public_dir=None, hidden_file=None, deliverable=None, **kwargs):
        self.questions_file = Path(questions_file)
        self.public_dir = Path(public_dir) if public_dir else None
        self.hidden_file = Path(hidden_file) if hidden_file else None
        self.deliverable = deliverable
        super().__init__(*args, questions_file=questions_file, public_dir=public_dir,
                         hidden_file=hidden_file, deliverable=deliverable, **kwargs)

    @staticmethod
    def name():
        return 'simbench'

    async def run(self, instruction, environment, context):
        if self.public_dir:
            for path in sorted(self.public_dir.iterdir()):
                await environment.upload_file(path, f'/app/{path.name}')
        else:
            await environment.upload_file(self.questions_file, '/app/questions.json')
        try:
            await super().run(instruction, environment, context)
        finally:
            if self.hidden_file:
                await self.grade_model(environment)
            elif self.deliverable:
                await self.collect(environment)
            else:
                try:
                    await environment.download_file(
                        '/app/work/predictions.json', self.logs_dir / 'predictions.json')
                except Exception:
                    pass  # Missing files are reported by the host alongside the transcript.

    async def close_pilots(self, environment, log):
        """Close pilots, then stop the agent's processes so nothing changes after it finishes."""
        for command, user in [(CLOSE, 'node'), (STOP_AGENT, 'node')]:
            try:
                result = await environment.exec(command, user=user, timeout_sec=60)
                log.append(f'$ {command}\n{result.return_code} {result.stdout or ""}{result.stderr or ""}')
            except Exception as error:
                log.append(f'$ {command}\n{type(error).__name__}: {error}')

    async def collect(self, environment):
        """Close pilots, stop the agent, then download its deliverable (graded on the host)."""
        log = []
        await self.close_pilots(environment, log)
        try:
            await environment.download_file(self.deliverable, self.logs_dir / Path(self.deliverable).name)
        except Exception as error:
            log.append(f'download {self.deliverable} failed: {type(error).__name__}: {error}')
        (self.logs_dir / 'model_run.txt').write_text('\n'.join(log))

    async def grade_model(self, environment):
        """Close pilots, stop the agent's processes, then run its model on the hidden policies."""
        log = []
        await self.close_pilots(environment, log)
        await environment.upload_file(self.hidden_file, '/app/hidden.json')
        try:
            result = await environment.exec(
                'cd /app/work && timeout 600 python3 /opt/simbench/run_model.py /app/hidden.json '
                '/app/work/hidden_predictions.json', user='node', timeout_sec=660)
            log.append(f'$ run_model\n{result.return_code} {result.stdout or ""}{result.stderr or ""}')
            await environment.download_file('/app/work/hidden_predictions.json',
                                            self.logs_dir / 'predictions.json')
        except Exception as error:
            log.append(f'run_model failed: {type(error).__name__}: {error}')
        (self.logs_dir / 'model_run.txt').write_text('\n'.join(log))


class DiscoveryCodex(Discovery, Codex):
    options_model = Options

    def _build_effective_config(self, openai_base_url):
        config = super()._build_effective_config(openai_base_url)
        config.update({'forced_login_method': 'chatgpt', 'cli_auth_credentials_store': 'file',
                       'web_search': 'disabled', 'mcp_servers': {}})
        config.setdefault('features', {})['multi_agent'] = False
        config['memories'] = {'generate_memories': False, 'use_memories': False}
        return config


class DiscoveryClaude(Discovery, ClaudeCode):
    options_model = ClaudeOptions
