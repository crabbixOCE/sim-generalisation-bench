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


class ClaudeOptions(ClaudeCodeOptions):
    questions_file: str


class Discovery:
    """Hand the agent its questions and collect its predictions, whichever CLI runs it."""

    def __init__(self, *args, questions_file, **kwargs):
        self.questions_file = Path(questions_file)
        super().__init__(*args, questions_file=questions_file, **kwargs)

    @staticmethod
    def name():
        return 'simbench'

    async def run(self, instruction, environment, context):
        await environment.upload_file(self.questions_file, '/app/questions.json')
        try:
            await super().run(instruction, environment, context)
        finally:
            try:
                await environment.download_file(
                    '/app/work/predictions.json', self.logs_dir / 'predictions.json')
            except Exception:
                pass  # Missing files are reported by the host alongside the transcript.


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
