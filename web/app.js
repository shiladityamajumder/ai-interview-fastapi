// A small client for the API, without a framework or a build step.
// Everything from the server is inserted as text, never as HTML.

const API = '/api/v1';
const main = document.getElementById('main');
const nav = document.getElementById('nav');
const notice = document.getElementById('notice');
let user = null;
let timer = null;
let latestRoute = 0;

// --- Helpers ----------------------------------------------------------------
function h(tag, attributes = {}, ...children) {
  const [name, ...classes] = tag.split('.');
  const node = document.createElement(name);
  if (classes.length) node.className = classes.join(' ');
  for (const [key, value] of Object.entries(attributes)) {
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value);
    else if (key in node && key !== 'list') node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat().filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

async function api(method, path, body) {
  const headers = {};
  const token = sessionStorage.getItem('token');
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(body);
  }
  const response = await fetch(API + path, { method, headers, body });
  if (response.ok) return response.status === 204 ? null : response.json();
  const problem = await response.json().catch(() => ({ detail: 'The server did not answer.' }));
  if (problem.code === 'session_ended') {
    signOutHere();
    location.hash = '#/';
  }
  const fields = (problem.errors ?? []).map((error) => `${error.field}: ${error.message}`);
  throw new Error([problem.detail, ...fields].join(' '));
}

function show(...children) {
  main.replaceChildren(...children.flat().filter(Boolean));
}

function say(message) {
  notice.textContent = message;
  clearTimeout(say.timer);
  say.timer = setTimeout(() => (notice.textContent = ''), 6000);
}

/** Run an action once, with its button disabled, and report errors. */
function doing(action) {
  return async (event) => {
    event.preventDefault();
    const button = event.submitter ?? event.currentTarget;
    button.disabled = true;
    try {
      await action(event);
    } catch (error) {
      say(error.message);
    } finally {
      button.disabled = false;
    }
  };
}

function field(label, name, attributes = {}, tag = 'input') {
  return h('label', {}, label, h(tag, { name, required: true, ...attributes }));
}

const values = (event) => Object.fromEntries(new FormData(event.target));
const button = (text, action, kind = 'button') => h(kind, { type: 'button', onclick: doing(action) }, text);
const plural = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`;

function signOutHere() {
  sessionStorage.removeItem('token');
  user = null;
}

// --- Signing in -------------------------------------------------------------
function signInPage(email) {
  if (!email) {
    return h('div.card.narrow', {},
      h('h1', {}, 'Sign in'),
      h('p.quiet', {}, 'We send a code to your email address. There is no password.'),
      h('form', { onsubmit: doing(async (event) => {
        const { email } = values(event);
        await api('POST', '/auth/code', { email });
        show(signInPage(email));
        main.querySelector('input').focus();
      }) },
      field('Email', 'email', { type: 'email', autocomplete: 'email' }),
      h('button.main', {}, 'Send code')));
  }
  return h('div.card.narrow', {},
    h('h1', {}, 'Enter the code'),
    h('p.quiet', {}, `We sent it to ${email}. It works for ten minutes.`),
    h('form', { onsubmit: doing(async (event) => {
      const session = await api('POST', '/auth/session', { email, code: values(event).code.trim() });
      sessionStorage.setItem('token', session.token);
      user = session.user;
      location.hash = '#/';
      route();
    }) },
    field('Code', 'code', { inputMode: 'numeric', autocomplete: 'one-time-code', maxLength: 6 }),
    h('button.main', {}, 'Sign in')));
}

function welcomePage() {
  const save = async (event, company) => {
    const form = values(event);
    user = await api('PATCH', '/me', { full_name: form.full_name });
    if (company) user = await api('POST', '/company', { name: form.company });
    route();
  };
  return [
    h('h1', {}, 'Welcome'),
    h('p.quiet', {}, 'What brings you here?'),
    h('div.card', {}, h('h3', {}, 'I am looking for a job'),
      h('form', { onsubmit: doing((event) => save(event, false)) },
        field('Your name', 'full_name', { autocomplete: 'name' }), h('div', {}, h('button.main', {}, 'Continue')))),
    h('div.card', {}, h('h3', {}, 'I am hiring'),
      h('form', { onsubmit: doing((event) => save(event, true)) },
        field('Your name', 'full_name', { autocomplete: 'name' }), field('Company', 'company'),
        h('div', {}, h('button.main', {}, 'Continue')))),
  ];
}

// --- For candidates ---------------------------------------------------------
const CANDIDATE_STATUS = {
  preparing: 'Writing your questions…',
  ready: 'Ready when you are',
  in_progress: 'In progress',
  evaluating: 'Submitted, being evaluated',
  completed: 'Submitted, the recruiter will decide',
  failed: 'Something went wrong. The recruiter can try again.',
};

async function candidatePage() {
  const [cvs, jobs, interviews] = await Promise.all([
    api('GET', '/cvs'), api('GET', '/jobs'), api('GET', '/interviews'),
  ]);
  const cv = cvs.items.find((item) => item.status === 'ready');
  const applied = new Set(interviews.items.map((interview) => interview.job_id));
  const waiting = cvs.items.some((item) => item.status === 'reading')
    || interviews.items.some((interview) => interview.status === 'preparing');
  if (waiting) refreshIn(2000);

  const file = h('input', { type: 'file', accept: '.pdf,.docx', hidden: true, onchange: async () => {
    // Saves the upload. Caddy would refuse a much larger file without saying why.
    if (file.files[0].size > 5 * 1024 * 1024) {
      say('The file can be at most 5 MB.');
      file.value = ''; // so that choosing the same file again is noticed
      return;
    }
    const form = new FormData();
    form.append('file', file.files[0]);
    try {
      await api('POST', '/cvs', form);
    } catch (error) {
      say(error.message);
    }
    route();
  } });

  return [
    h('h1', {}, `Hello ${user.full_name}`),
    h('h2', {}, 'Your CV'),
    cvs.items.slice(0, 3).map((item) => h('div.card', {},
      h('div.row', {}, h('h3', {}, item.filename),
        h(`span.end.${{ ready: 'good', failed: 'bad' }[item.status] ?? 'quiet'}`, {},
          { reading: 'Reading…', ready: 'Ready', failed: 'Not usable' }[item.status])),
      item.problem && h('p.bad', {}, item.problem),
      item.profile && h('p.quiet', {}, item.profile.headline),
      item.profile && h('div.row', {}, item.profile.skills.map((skill) => h('span.tag', {}, skill))))),
    file,
    h('button', { type: 'button', onclick: () => file.click() }, cvs.total ? 'Upload another' : 'Upload a PDF or Word file'),
    interviews.total > 0 && h('h2', {}, 'Your interviews'),
    interviews.items.map((interview) => h('div.card.row', {},
      h('div', {}, h('h3', {}, interview.job_title),
        h('p.quiet', {}, `${interview.company} · ${CANDIDATE_STATUS[interview.status]}`)),
      ['ready', 'in_progress'].includes(interview.status)
        && h('a.end', { href: `#/interview/${interview.id}` }, 'Open'),
      interview.decision && h('span.end', {}, interview.decision === 'advance' ? 'You are in the next round' : 'Not selected'))),
    h('h2', {}, 'Open jobs'),
    jobs.items.filter((job) => !applied.has(job.id)).map((job) => h('div.card', {},
      h('div.row', {}, h('h3', {}, job.title), h('span.quiet', {}, job.company.name),
        h('span.end', {}, h('button.main', { type: 'button', disabled: !cv, onclick: doing(async () => {
          await api('POST', `/jobs/${job.id}/interviews`, { cv_id: cv.id });
          route();
        }) }, 'Apply'))),
      h('p', {}, job.description),
      h('p.quiet', {}, `${plural(job.question_count, 'question')} in ${job.minutes} minutes, about ${job.skills.join(', ')}`))),
    !cv && h('p.quiet', {}, 'Upload your CV to apply.'),
  ].flat();
}

async function interviewPage(id) {
  const interview = await api('GET', `/interviews/${id}`);
  if (interview.status === 'ready') {
    return h('div.card.narrow', {},
      h('h1', {}, interview.job_title),
      h('p', {}, `${plural(interview.question_count, 'question')}, ${interview.minutes} minutes in total. You see one question at a time and cannot go back.`),
      h('p.quiet', {}, 'An AI compares your answers with what the recruiter is looking for. A person makes the decision.'),
      h('p', {}, h('button.main', { type: 'button', onclick: doing(async () => {
        await api('POST', `/interviews/${id}/start`);
        route();
      }) }, 'Start')));
  }
  if (!interview.question) {
    return h('div.card.narrow', {}, h('h1', {}, 'Thank you'),
      h('p', {}, CANDIDATE_STATUS[interview.status]), h('a', { href: '#/' }, 'Back to your interviews'));
  }
  const secondsLeft = () => Math.max(0, Math.round((new Date(interview.deadline) - Date.now()) / 1000));
  if (secondsLeft() === 0) {
    refreshIn(3000);
    return h('div.card.narrow', {}, h('h1', {}, 'Time is up'), h('p', {}, 'Your answers are being handed in.'));
  }
  const draft = `draft-${interview.question.id}`; // survives a reload
  const send = async (text) => {
    await api('POST', `/interviews/${id}/answers`, { question_id: interview.question.id, text });
    sessionStorage.removeItem(draft);
  };
  const clock = h('span.end.timer.quiet');
  const tick = async () => {
    const seconds = secondsLeft();
    clock.textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')} left`;
    if (seconds > 0) return;
    clearInterval(timer);
    const unfinished = sessionStorage.getItem(draft)?.trim();
    if (unfinished) await send(unfinished).catch((error) => say(error.message));
    route();
  };
  tick();
  timer = setInterval(tick, 1000);
  return h('div', {},
    h('div.row', {}, h('span.quiet', {}, `Question ${interview.question.position} of ${interview.question_count}`), clock),
    h('h1', {}, interview.question.text),
    h('form', { onsubmit: doing(async (event) => {
      await send(values(event).text);
      route();
    }) },
    h('textarea', { name: 'text', required: true, maxLength: 10000, ariaLabel: 'Your answer', value: sessionStorage.getItem(draft) ?? '',
      oninput: (event) => sessionStorage.setItem(draft, event.target.value) }),
    h('div', {}, h('button.main', {}, interview.question.position === interview.question_count ? 'Submit interview' : 'Next question'))));
}

// --- For recruiters ---------------------------------------------------------
async function recruiterPage() {
  const jobs = await api('GET', '/company/jobs');
  return [
    h('div.row', {}, h('h1', {}, user.company.name), h('a.end', { href: '#/new-job' }, 'New job')),
    jobs.total === 0 && h('p.quiet', {}, 'Publish a job to receive applications.'),
    jobs.items.map((job) => h('div.card.row', {},
      h('div', {}, h('h3', {}, job.title), h('p.quiet', {}, `${job.is_open ? 'Open' : 'Closed'} · ${job.skills.join(', ')}`)),
      h('a.end', { href: `#/job/${job.id}` }, 'Candidates'))),
  ].flat();
}

function newJobPage() {
  return h('div', {}, h('h1', {}, 'New job'),
    h('form', { onsubmit: doing(async (event) => {
      const form = values(event);
      const job = await api('POST', '/jobs', {
        title: form.title,
        description: form.description,
        skills: form.skills.split(',').map((skill) => skill.trim()).filter(Boolean),
        question_count: Number(form.question_count),
        minutes: Number(form.minutes),
      });
      location.hash = `#/job/${job.id}`;
    }) },
    field('Title', 'title', { maxLength: 100 }),
    field('What the job is about', 'description', { className: 'short', maxLength: 10000 }, 'textarea'),
    field('Skills to ask about, separated by commas', 'skills', { placeholder: 'Python, PostgreSQL' }),
    field('Number of questions', 'question_count', { type: 'number', min: 1, max: 10, value: 5 }),
    field('Minutes for all of them', 'minutes', { type: 'number', min: 5, max: 120, value: 30 }),
    h('div', {}, h('button.main', {}, 'Publish'))));
}

const STATUS = {
  preparing: 'Writing questions', ready: 'Not started', in_progress: 'Answering',
  evaluating: 'Being evaluated', completed: 'Evaluated', failed: 'Failed',
};
const DECISION = { advance: 'Next round', reject: 'Rejected' };

async function jobPage(id) {
  const [job, candidates] = await Promise.all([api('GET', `/jobs/${id}`), api('GET', `/jobs/${id}/candidates`)]);
  if (candidates.items.some((row) => !['completed', 'failed'].includes(row.status))) refreshIn(5000);
  return [
    h('a', { href: '#/' }, 'All jobs'),
    h('div.row', {}, h('h1', {}, job.title), h('span.end', {}, button(job.is_open ? 'Close job' : 'Open again', async () => {
      await api('PATCH', `/jobs/${id}`, { is_open: !job.is_open });
      route();
    }))),
    h('p.quiet', {}, `${plural(job.question_count, 'question')} about ${job.skills.join(', ')}`),
    candidates.total === 0
      ? h('p.quiet', {}, 'Nobody has applied yet.')
      : h('table', {},
        h('thead', {}, h('tr', {}, ['Candidate', 'Score', 'Status', 'Decision'].map((title) => h('th', {}, title)))),
        h('tbody', {}, candidates.items.map((row) => h('tr', {},
          h('td', {}, h('a', { href: `#/report/${row.id}` }, row.user.full_name || row.user.email)),
          h('td.score', {}, row.score ?? '–', row.talks_to_model && h('div.note.warn', {}, 'Read the answers')),
          h('td', {}, STATUS[row.status]),
          h('td', {}, DECISION[row.decision] ?? '–'))))),
  ];
}

const VERDICT = {
  covered: ['Covered', 'good'],
  partial: ['Partly', 'warn'],
  missing: ['Missing', 'bad'],
  unverified: ['Check this', 'warn'],
};

async function reportPage(id) {
  const report = await api('GET', `/interviews/${id}/report`);
  if (['preparing', 'evaluating'].includes(report.status)) refreshIn(3000);
  const decide = (decision) => async () => {
    await api('POST', `/interviews/${id}/decision`, { decision });
    route();
  };
  return [
    h('a', { href: `#/job/${report.job_id}` }, 'All candidates'),
    h('div.row', {},
      h('div', {}, h('h1', {}, report.user.full_name || report.user.email),
        h('p.quiet', {}, [report.profile?.headline, STATUS[report.status]].filter(Boolean).join(' · '))),
      report.score !== null && h('span.end.score.big', { title: 'Average of all questions, out of 100' }, report.score)),
    report.profile && h('div.row', {}, report.profile.skills.map((skill) => h('span.tag', {}, skill))),
    report.status === 'completed' && h('div.card.row', {},
      h('span', {}, report.decision ? `Your decision: ${DECISION[report.decision]}` : 'The score is a suggestion. The decision is yours.'),
      h('span.end.row', {}, button('Reject', decide('reject')), button('Next round', decide('advance'), 'button.main'))),
    report.status === 'failed' && h('div.card.row', {}, 'The AI did not manage to finish this.',
      h('span.end', {}, button('Try again', async () => {
        await api('POST', `/interviews/${id}/retry`);
        route();
      }))),
    report.questions.map((question) => h('div.card', {},
      h('div.row', {}, h('span.tag', {}, question.skill), h('span.end.score', {}, question.score ?? '–')),
      h('h3', {}, question.text),
      h('p.answer', {}, question.answer ?? 'No answer'),
      question.talks_to_model && h('p.warn', {}, 'This answer seems to talk to the AI instead of you. Judge it yourself: the score may be wrong.'),
      question.feedback && h('p.quiet', {}, question.feedback),
      h('ul.findings', {}, (question.findings ?? []).map((finding) => h('li', {},
        h(`span.verdict.${VERDICT[finding.verdict][1]}`, {}, VERDICT[finding.verdict][0]),
        h('div', {}, finding.point,
          finding.quote && h('div.quiet', {}, `“${finding.quote}”`),
          finding.verdict === 'unverified' && h('div.quiet', {}, 'The AI gave no usable quote for this, so it does not count.'))))))),
  ].flat();
}

// --- Navigation -------------------------------------------------------------
function refreshIn(milliseconds) {
  timer = setTimeout(route, milliseconds);
}

async function route() {
  clearInterval(timer);
  const current = ++latestRoute;
  const [, page, id] = location.hash.split('/');
  try {
    if (!user && sessionStorage.getItem('token')) user = await api('GET', '/me');
    nav.replaceChildren(...(user ? [h('span.hide-small', {}, user.email), button('Sign out', async () => {
      await api('DELETE', '/auth/session');
      signOutHere();
      location.hash = '#/';
      route();
    })] : []));
    let content;
    if (!user) content = signInPage();
    else if (!user.full_name) content = welcomePage();
    else if (user.company) {
      content = await ({ 'new-job': newJobPage, job: jobPage, report: reportPage }[page] ?? recruiterPage)(id);
    } else content = await ({ interview: interviewPage }[page] ?? candidatePage)(id);
    if (current === latestRoute) show(content); // not if the user has moved on
  } catch (error) {
    if (user) show(h('p', {}, error.message), h('a', { href: '#/' }, 'Back to the start'));
    else show(signInPage());
  }
}

addEventListener('hashchange', route);
route();
