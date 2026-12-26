# Frontend review

The screen check applies to every visible change except a typo fix, and the wording read to each one that adds or rewrites wording. The rest applies when **Frontend review** is `on` in PROJECT_CONFIG.md.

## Wording read

Do this on the draft before building, and again on the finished screens if any wording differs from the draft:

- List all the wording in the order a person meets it, from the link preview, message, or email through each screen and button to what follows, including the unchanged wording around the change. Label each line (heading, button, error), with one list per path.
- Give a fresh subagent only that list, who the reader is, and questions 1 to 3 below, asked across the whole sequence. Without subagents, reread the list from the top as that person.
- Fix the findings your change causes, cutting before rewording, and list the others in the PR as found work. If one goes against an operator decision, keep the decision and report the conflict.

## Screen check

Look at each changed screen whole, on desktop and mobile, once per PR; for a shared component, one representative screen is enough. From the screenshots alone, write one sentence saying what the screen is for and what to do first; if you can't, the screen fails. Then answer each question. Fix each "no" that your change causes, and list the others in the PR as found work instead of widening the change.

1. Does each fact, question, choice, and control appear only once, counting two that mean nearly the same, and keep one name throughout? A repeat that helps someone act, such as a button on each row, is fine.
2. Would someone using this screen miss each element, line, and word if it were gone? Keep what the law or safety requires.
3. Would an average person understand every word, at about an eighth-grade reading level, with nothing internal or technical showing, and does every line agree with the others, unlike a "free" plan that asks for a card? Keep text that explains consequences or prevents mistakes.
4. Is each control beside what it acts on and clearly a control, with the main action the easiest to find?
5. Does the main content start within the first viewport height on mobile, with no large unused space or oversized images on either size?
6. Do rows, icons, and gaps line up, with similar things looking alike and nothing clipped, crowded, or overflowing?
7. Do size and contrast match importance, with readable text and easy mobile tap targets?
8. Is everything shown useful now, with no empty sections, expired items, or questions that don't apply?

## Setup once

- Create `docs/ui/templates.json` with `viewports` and `templates`, giving each distinct page template or materially different state a stable `id`, `title`, representative `path`, optional `parent`, and a visible `ready` selector; data-only variants share an entry. When an existing project runner already captures these pages, record its command in PROJECT_CONFIG.md and skip the manifest and sitemap; its page names replace template IDs below, and the PR lists the pages and viewports reviewed.
- Wrap the configured capture command with the project's server startup and safe sample-data setup, using `--setup <module>` when a capture needs authentication or interaction.
- Keep captures reproducible with fixed data, fonts, and rendering environment, and, when **Screenshots** is `committed`, wire `--check` into PR verification for UI, styles, layouts, assets, dependencies, or capture-setup changes.

Manifest shape (replace the example route and selector):

```json
{
  "viewports": {
    "desktop": { "width": 1440, "height": 900 },
    "mobile": { "width": 390, "height": 844 }
  },
  "templates": [
    { "id": "home", "title": "Home", "path": "/", "ready": "main" },
    { "id": "detail", "title": "Detail", "parent": "home", "path": "/items/example", "ready": "main" }
  ]
}
```

The optional setup module exports `prepare(context)` for authentication and
`ready(page, template)` for interactions and data readiness after navigation;
when data loads client-side, wait there for loading states (skeletons, `aria-busy`) to clear.
Keep credentials and browser session files out of source control.

## Capture and review

- Run the capture command after frontend changes, including copy, and commit the generated `docs/ui/README.md` sitemap and, per **Screenshots**, `docs/ui/screenshots/<id>/{desktop,mobile}.png` with the change.
- Give the configured reviewer only the affected captures, their viewport sizes, and the screen check first, so it reads each screen as a new visitor would. After it returns its answers, give it the intended change, previous images, and sitemap to compare before shipping.
- Fix findings your change caused, by template ID and viewport, and list the rest in the PR as found work; regenerate the batch, and have the reviewer verify fixes within the existing review-cycle limit.
- Link the sitemap and record the reviewed code commit and result in the PR; report unavailable capture or visual review as a blocker.

The CLI reuses one browser for the batch; `--check` compares without overwriting.
Image comparison allows one color level of rounding noise per channel.
These captures supply the screenshots required by AGENTS.md.
