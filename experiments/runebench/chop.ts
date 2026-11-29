// One real chop; the stock network encoder exposes only whole XP to the SDK.
import { BotSDK } from '/app/sdk/index';
import { BotActions } from '/app/sdk/actions';
const sdk = new BotSDK({ botUsername: 'agent', password: 'test',
    gatewayUrl: 'ws://localhost:7780', autoLaunchBrowser: false });
try {
    await sdk.connect();
    await sdk.waitForCondition(s => s.inGame && s.skills.length > 0, 20000);
    const bot = new BotActions(sdk);
    await bot.skipTutorial();
    const result = await bot.chopTree(/^tree$/i);
    if (!result.success) throw new Error(result.message);
    console.log(result.message);
} finally {
    sdk.disconnect();
}
process.exit(0);
