import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const workflow = JSON.parse(
  fs.readFileSync(path.join(root, 'workflows', 'jobrapido-job-watch.json'), 'utf8')
);
const node = workflow.nodes.find((item) => item.name === 'Keep only new jobs and build digest');
assert.ok(node, 'workflow must contain the Code node');
const code = node.parameters.jsCode;
const rawRows = JSON.parse(fs.readFileSync(path.join(root, 'examples', 'raw-run.json'), 'utf8'));

const settings = {
  searchUrls: '',
  keyword: 'python',
  location: 'New York, NY',
  country: 'us',
  maxResults: 25,
  dedupeDays: 30,
  slackWebhookUrl: 'https://hooks.slack.com/services/REPLACE/WITH/YOUR/WEBHOOK',
};

function runCode(input, staticData, config = settings) {
  const $input = { all: () => input.map((json) => ({ json })) };
  const $getWorkflowStaticData = (scope) => {
    assert.equal(scope, 'global');
    return staticData;
  };
  const $ = (name) => {
    assert.equal(name, 'Set watch settings');
    return { first: () => ({ json: config }) };
  };
  const fn = new Function('$input', '$getWorkflowStaticData', '$', code);
  return fn($input, $getWorkflowStaticData, $);
}

const state = {};
let out = runCode([rawRows], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 10);
assert.equal(out[0].json.companyCount, 7);
assert.equal(out[0].json.subject, 'Jobrapido job alert: 10 new jobs');
assert.equal(out[0].json.slackWebhookUrl, settings.slackWebhookUrl);
assert.equal(out[0].json.jobs.length, 10);
assert.deepEqual(
  out[0].json.jobs.map((job) => job.job_id),
  [
    '7565688350149967872',
    '893575677947674624',
    '4289811102935547904',
    '1290304727656955904',
    '9055595050385276928',
    '1888197332407681024',
    '3108754470163447808',
    '3814868997959057408',
    '3089597126095667200',
    '2602948469278638080',
  ]
);
const first = out[0].json.jobs[0];
assert.equal(first.job_key, 'jobrapido:7565688350149967872');
assert.equal(first.title, 'Senior DevSecOps Engineer (Python)');
assert.equal(first.company, 'Pinnacle Technical Resources');
assert.equal(first.location, 'New York City, NY');
assert.equal(first.posted, '01 Dec');
assert.equal(first.description, '');
assert.equal(first.source_website, 'www.monster-je.com');
assert.equal(first.source, 'Jobrapido');
assert.equal(first.search, 'https://us.jobrapido.com/?w=python&l=New+York%2C+NY');
assert.ok(first.url.startsWith('https://open.app.jobrapido.com/us/7565688350149967872/'));
assert.ok(out[0].json.digest.includes('Jobrapido jobs: 10 new jobs across 7 companies'));
assert.ok(out[0].json.digest.includes('1. Senior DevSecOps Engineer (Python) - Pinnacle Technical Resources'));
assert.ok(out[0].json.digest.includes('New York City, NY | 01 Dec | www.monster-je.com'));
assert.ok(out[0].json.digest.includes('https://open.app.jobrapido.com/us/7565688350149967872/'));
assert.ok(out[0].json.digest.includes('Jobs from Jobrapido | Powered by https://apify.com/benthepythondev/jobrapido-scraper'));
assert.ok(state.jobrapidoJobsSeen['jobrapido:7565688350149967872']);

// Second run with the same rows returns no items, so Slack and Sheets are skipped.
assert.deepEqual(runCode([rawRows], state), []);

// Only the unseen job is returned on a later run, with singular wording.
const newJob = { ...rawRows[0], job_id: '9999999999999999999', title: 'Python Developer', company: 'Acme Corp' };
out = runCode([[rawRows[0], newJob]], state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.subject, 'Jobrapido job alert: 1 new job');
assert.equal(out[0].json.jobs[0].job_id, '9999999999999999999');
assert.equal(out[0].json.jobs[0].job_key, 'jobrapido:9999999999999999999');
assert.ok(out[0].json.digest.includes('Jobrapido jobs: 1 new job across 1 company'));
assert.ok(out[0].json.digest.includes('1. Python Developer - Acme Corp'));

// The Actor's empty-result marker and malformed rows are ignored.
assert.deepEqual(runCode([{ status: 'no_results' }], {}), []);
assert.deepEqual(runCode([], {}), []);
assert.deepEqual(runCode([{}, { title: '', url: 'https://open.app.jobrapido.com/us/1/' }], {}), []);

// Duplicate rows inside one response are removed by job key.
out = runCode([rawRows[0], { ...rawRows[0], title: 'Duplicate copy' }], {});
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.jobs[0].title, 'Senior DevSecOps Engineer (Python)');

// A row without a job_id falls back to a normalized URL key without query tracking.
out = runCode(
  [{ title: 'Python Developer', url: 'https://Open.App.Jobrapido.com/us/42/?w=python&uuid=abc', company: '' }],
  {}
);
assert.equal(out[0].json.jobs[0].job_key, 'jobrapido:url:https://open.app.jobrapido.com/us/42');
assert.equal(out[0].json.jobs[0].source, 'Jobrapido');
assert.ok(out[0].json.digest.includes('1. Python Developer\n'));
assert.ok(!out[0].json.digest.includes(' - \n'));

// Long descriptions are clipped in the digest only.
const longDescription = 'x'.repeat(300);
out = runCode([{ ...rawRows[0], description: longDescription }], {});
assert.equal(out[0].json.jobs[0].description.length, 300);
assert.ok(out[0].json.digest.includes('x'.repeat(240)));
assert.ok(!out[0].json.digest.includes('x'.repeat(241)));

// Seen keys older than 30 days are pruned and may alert again.
const oldState = {
  jobrapidoJobsSeen: {
    'jobrapido:7565688350149967872': Date.now() - 40 * 24 * 60 * 60 * 1000,
    stale: Date.now() - 40 * 24 * 60 * 60 * 1000,
  },
};
out = runCode([rawRows[0]], oldState);
assert.equal(out[0].json.count, 1);
assert.ok(!('stale' in oldState.jobrapidoJobsSeen));
assert.ok(oldState.jobrapidoJobsSeen['jobrapido:7565688350149967872'] > Date.now() - 60 * 1000);

// Custom dedupeDays: a key seen 10 days ago alerts again when dedupeDays is 7.
const weekState = {
  jobrapidoJobsSeen: { 'jobrapido:7565688350149967872': Date.now() - 10 * 24 * 60 * 60 * 1000 },
};
out = runCode([rawRows[0]], weekState, { ...settings, dedupeDays: 7 });
assert.equal(out[0].json.count, 1);

// A key seen 10 days ago stays suppressed with the default 30-day window.
const keptState = {
  jobrapidoJobsSeen: { 'jobrapido:7565688350149967872': Date.now() - 10 * 24 * 60 * 60 * 1000 },
};
assert.deepEqual(runCode([rawRows[0]], keptState), []);

const httpNode = workflow.nodes.find((item) => item.name === 'Run Jobrapido Scraper Actor');
const expr = httpNode.parameters.body.slice(1).replace(/^\{\{/, '').replace(/\}\}$/, '');
const payload = JSON.parse(new Function('$json', `return ${expr}`)({
  ...settings,
  searchUrls: 'https://us.jobrapido.com/?w=python, https://uk.jobrapido.com/?w=developer\nhttps://us.jobrapido.com/?w=python',
  keyword: ' developer ',
  location: ' London ',
  country: ' UK ',
  maxResults: 15,
}));
assert.deepEqual(payload, {
  searchUrls: [
    'https://us.jobrapido.com/?w=python',
    'https://uk.jobrapido.com/?w=developer',
  ],
  keyword: 'developer',
  location: 'London',
  country: 'uk',
  maxResults: 15,
});
const defaultPayload = JSON.parse(new Function('$json', `return ${expr}`)(settings));
assert.deepEqual(defaultPayload, {
  searchUrls: [],
  keyword: 'python',
  location: 'New York, NY',
  country: 'us',
  maxResults: 25,
});
const cappedPayload = JSON.parse(new Function('$json', `return ${expr}`)({ ...settings, maxResults: 5000 }));
assert.equal(cappedPayload.maxResults, 1000);
const flooredPayload = JSON.parse(new Function('$json', `return ${expr}`)({ ...settings, maxResults: 0 }));
assert.equal(flooredPayload.maxResults, 25);

console.log('workflow code harness: all checks passed');
