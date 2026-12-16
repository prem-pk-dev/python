import {browserProviderForWorker} from './browser-run-launch.mjs';
import {executeBrowserAudit} from './browser-executor.mjs';
import {createBrowserBudget} from './browser-budget.mjs';

// Deployment gate remains closed until account quota and retention are verified.
// Never derive this policy from user input or request headers.
const verifiedPolicy=Object.freeze({privacyVerified:false,freeOnly:false});
export async function runWorkerBrowserAudit(env,{audit,signal,authorized=false,budget}={}){
 return executeBrowserAudit({
  provider:browserProviderForWorker(env,verifiedPolicy),
  audit,signal,authorized,
  budget:budget??createBrowserBudget(),
  budgetMs:45000
 });
}
