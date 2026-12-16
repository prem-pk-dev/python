import {launch} from '@cloudflare/playwright';
import {createBrowserRunProvider} from './browser-run-provider.mjs';

// Internal deployment policy only; never accept these flags from an HTTP request.
export function browserProviderForWorker(env, verifiedPolicy){
 return createBrowserRunProvider({
  binding:env.AUDIT_BROWSER,
  launch,
  policy:verifiedPolicy
 });
}
