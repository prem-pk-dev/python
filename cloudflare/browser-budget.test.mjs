import test from 'node:test';
import assert from 'node:assert/strict';
import {createBrowserBudget} from './browser-budget.mjs';
test('reserves one unit and charges elapsed time',()=>{let t=0;const b=createBrowserBudget({now:()=>t});const r=b.reserve();assert.equal(r.budgetMs,45000);assert.equal(b.reserve(),null);t=12000;assert.deepEqual(b.settle(r,{cleanupConfirmed:true}),{remainingMs:468000,blocked:false})});
test('cleanup uncertainty blocks further execution',()=>{const b=createBrowserBudget({now:()=>0});const r=b.reserve();assert.deepEqual(b.settle(r),{remainingMs:435000,blocked:true});assert.equal(b.reserve(),null)});
test('quota rejection blocks further execution',()=>{const b=createBrowserBudget();const r=b.reserve();assert.equal(b.settle(r,{cleanupConfirmed:true,quotaRejected:true}).blocked,true);assert.equal(b.reserve(),null)});
test('exhaustion and invalid token',()=>{let t=0;const b=createBrowserBudget({limitMs:1000,now:()=>t});const r=b.reserve();assert.throws(()=>b.settle({}));t=1000;b.settle(r,{cleanupConfirmed:true});assert.equal(b.reserve(),null)});
