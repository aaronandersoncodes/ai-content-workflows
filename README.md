# AI Content Workflows (Make.com + OpenAI)

Two production LLM workflows I designed, built and ran for my integration agency, 1ntegrate. Both connect the OpenAI API to everyday business tools through Make.com, keep a human in the loop before anything publishes, and were built to solve a real operating problem: a two-person company that needed consistent content without the hours it takes to write it.

Video walkthroughs: [YouTube: @aaronbuildsautomations](https://www.youtube.com/@aaronbuildsautomations)

---

## 1. Weekly Blog Post Generator

**Problem:** Content went out inconsistently because writing it competed with client delivery, sales and running the business. SEO rewards consistency.

**What it does:** Every Monday at 6:00 a.m., it picks the next queued topic, generates a long-form post plus LinkedIn and short social versions, stores everything, and notifies me in Slack to review and edit before anything is posted.

**Flow:**

```
Google Sheets (topic queue, status = pending)
  -> OpenAI Assistant: 500-word blog post (title, SEO keywords, brief as input)
  -> OpenAI Assistant: LinkedIn cut (built from the long-form output)
  -> OpenAI Assistant: short social cut (built from the long-form output)
  -> Google Sheets: log every output (acts as a simple database)
  -> Notion: create a review page with all three versions
  -> Slack: notify me that a draft is ready
  -> Google Sheets: mark the topic done so it never runs twice
```

**Design decisions:**
- **One model call per output (prompt chaining).** My first version asked for all three formats in a single call and quality was inconsistent. Splitting into three calls, each building on the long-form draft, fixed it.
- **Grounded in my own material.** The OpenAI Assistant carries instructions about the business plus uploaded knowledge files (including my post history) so drafts match my voice and current focus areas.
- **Human review is the end state, not publishing.** Some weeks I reject the draft and write my own. The workflow does the upfront work; judgment stays with a person.
- **Idempotent by design.** A status filter and a final status update keep the same topic from being processed twice.

**Tools:** Make.com, OpenAI Assistants API, Google Sheets, Notion, Slack

---

## 2. Email-Driven Content Assistant

**Problem:** Ideas show up at inconvenient times (often late at night) and die before they become content.

**What it does:** I email an idea to a Make mailhook. The workflow routes the email by intent, sends back an outline for me to edit, and when I reply with my edits, returns three channel-ready versions plus a generated image.

**Flow:**

```
Email -> Make mailhook -> router
  Route 1, subject contains "inspire":
    OpenAI: generate an outline as formatted HTML
    -> Gmail: reply in the same thread with the outline and plain instructions on what to do next
  Route 2, body contains "draft post" (my edited reply):
    OpenAI: long-form, medium (Facebook/Instagram/LinkedIn) and short (X) versions
    -> OpenAI: write an image prompt from the content
    -> DALL-E: generate a square image
    -> Gmail: reply with all versions and the image
    -> Google Sheets: log the request, sender, trigger and output
  Fallback route:
    -> Gmail: explain the keywords that start each path
```

**Design decisions:**
- **Outline first, then draft.** A one-sentence idea is too thin to write from. The outline step lets a person steer the content before the model writes the long-form version.
- **The interface is email.** No new tool to learn. The workflow replies in the same thread and tells the user exactly what happens next, so nobody has to remember how it works.
- **Routes for different starting points.** A fully formed draft can skip the outline step and go straight to Route 2.
- **A fallback path** handles requests that match neither route instead of failing silently.
- **Works for multiple users.** It replies to whoever sent the email, so a second person used it without any setup.

**Tools:** Make.com, OpenAI API, DALL-E, Gmail, Google Sheets

---

## Files

| File | What it is |
|---|---|
| `blueprints/blog-post-generator.blueprint.json` | Make scenario export for workflow 1 |
| `blueprints/email-content-assistant.blueprint.json` | Make scenario export for workflow 2 |
| `screenshots/` | Scenario diagrams and sample outputs |
| `scripts/sanitize_blueprint.py` | Strips secrets and account-specific IDs from a Make export before it is committed |

Blueprints have had credentials, webhook and mailhook addresses, email addresses, spreadsheet IDs and assistant IDs removed. To use one, import it into Make, then connect your own OpenAI, Google, Notion, Slack and Gmail accounts.

### Sanitizing a blueprint

Make exports carry connection IDs, hook URLs, sheet IDs and OpenAI assistant IDs. Nothing goes into this repo until it has been through the sanitizer:

```bash
python3 scripts/sanitize_blueprint.py raw/blog-post-generator.json blueprints/blog-post-generator.blueprint.json
```

It replaces sensitive values with `REDACTED`, prints a report of every field it changed, and exits with code 2 if anything that looks like a secret survives, so it can run as a pre-commit check. `raw/` is git-ignored, so the unsanitized exports never get committed.

Run the tests with `python3 -m unittest discover -s tests`.

---

## What's next

I'm building a voice agent on ElevenLabs for contractor support ("Where's my payment?", "How do I submit an invoice?"), including a test set used to measure quality before launch. It will live in its own repository.
