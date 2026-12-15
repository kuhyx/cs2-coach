// Claude's review after each session (coach/sessionreview.py) and kuhy's pick per drill
// change: implement, implement with his changes (a note), or not.
import { post } from '../lib/api'
import { box, empty, h, ibtn, ico, mount } from '../lib/dom'
import type { DrillChange, Review, State } from '../lib/types'

const list = (title: string, items: string[]): HTMLElement =>
  h('div', { class: 'review-list' }, h('h3', {}, title), h('ul', {}, ...items.map((t) => h('li', {}, t))))

function change(c: DrillChange): HTMLElement {
  const note = h('textarea', { class: 'input', rows: '2', 'aria-label': 'Your changes', placeholder: 'Your changes' }) as HTMLTextAreaElement
  note.value = c.note ?? ''
  const pick = (choice: string) => () => void post('suggestion', { id: c.id, choice, note: note.value })
  return h('div', { class: `drill-change${c.choice ? ` picked-${c.choice}` : ''}`, id: c.id },
    h('h4', {}, `${c.drill}: ${c.title}`),
    h('p', {}, c.change), h('p', { class: 'muted' }, c.why), note,
    h('div', { class: 'review-actions' },
      ibtn('act.implement', pick('implement'), `btn ${c.choice === 'implement' ? 'btn-primary' : 'btn-ghost'}`),
      ibtn('act.change', pick('change'), `btn ${c.choice === 'change' ? 'btn-primary' : 'btn-ghost'}`),
      ibtn('act.skip', pick('skip'), `btn ${c.choice === 'skip' ? 'btn-primary' : 'btn-ghost'}`)))
}

function one(r: Review): HTMLElement {
  const head = h('h2', {}, `${r.date} · ${r.drill}`)
  if (r.status !== 'done' || !r.review) {
    return h('section', { class: 'box span-12 review', id: `r${r.id}` }, head, h('p', { class: 'muted' }, r.status === 'pending' ? 'Claude is reviewing this session…' : 'The review failed.'))
  }
  const v = r.review
  return h('section', { class: 'box span-12 review', id: `r${r.id}` }, head, h('p', {}, v.summary),
    list('Right', v.right), list('Wrong', v.wrong), list('Improve', v.improve),
    list('Drills next', v.drills.map((d) => `${d.drill}: ${d.why}`)),
    ...v.drill_changes.map(change))
}

export function renderReviews(root: HTMLElement, st: State): void {
  const rs = st.reviews ?? []
  if (!rs.length) {
    mount(root, box('nav.reviews', '', empty()))
    return
  }
  mount(root, h('div', { class: 'grid' }, h('div', { class: 'span-12' }, ico('nav.reviews')), ...rs.map(one)))
}
