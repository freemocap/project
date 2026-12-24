# Writing pull requests across the FreeMoCap repos

How to write and link pull requests when one piece of work changes more than one repo. It is based on a pair that needed many corrections from the owner before it was right. Read [AGENTS.md](../AGENTS.md) first: it decides what needs the owner's yes.

**Finished examples:** [freemocap/freemocap#991](https://github.com/freemocap/freemocap/pull/991) and [freemocap/skellycam#153](https://github.com/freemocap/skellycam/pull/153). Copy how they ended up, not their edit history.

Rules marked **(owner)** are the owner's own corrections. The rest are lessons from the same work.

## One repo, one pull request, one story

- **(owner)** A description covers only what changed in its own repo. No pictures, buttons, tooltips or wording from another repo, even when the work belongs together.
- Before writing, list the files that really changed and write from that list:

  ```bash
  gh pr diff <number> -R freemocap/<repo> --name-only
  ```

- List each issue in one pull request only: the one with the main fix. The issue may be logged in another repo. The exposure bugs are logged in freemocap but were fixed in skellycam, so only the skellycam pull request lists them.
- If a fix has a part in each repo, each description covers its own part. Example: skellycam sets the exposure limit; freemocap shows the tooltip.

| Change | Repo |
|---|---|
| Camera capture, exposure, detection, recording, Rust backend | skellycam |
| Interface, calibration and mocap tasks, playback, video grid | freemocap |

## Linking the two

- **(owner)** The one that must wait says so in one line near the top: `Do not merge before freemocap/skellycam#153.` No explanation.
- The other says `freemocap/freemocap#991 depends on this.`
- Work out the order from `[tool.uv.sources]` in `repos/freemocap/pyproject.toml`. FreeMoCap installs skellycam from `development`, so skellycam merges first.
- Always write `owner/repo#number` across repos. A bare `#153` points to the wrong repo.
- **(owner)** Leave out pull requests that are already merged or don't matter here.

## Layout

1. One or two sentences on what it is. The owner's wording: "FreeMoCap uplift for macOS camera handling. Fixes errors on plugging more in, dropping connection, unplugging, and swapping."
2. The merge order line.
3. One section per area worked on, such as Cameras, Video grid, Calibration, Stopping tasks, Icons, Small fixes.
4. Mac vs Windows.
5. Tested on.

Each area has a short sentence, a picture if something visible changed, then its issues.

## Issues

- **(owner)** List them with full titles, as bullets, under the area they belong to. Never as a row of bare numbers.
- GitHub fills in the title by itself when a bullet holds only the reference:

  ```markdown
  **Issues**
  - #976
  - freemocap/freemocap#973
  ```

- In a normal sentence GitHub shows only the number. Inside a bullet with other text it puts the whole title mid-sentence, which is unreadable. Keep references in their own bullets.
- **(owner)** Issue titles start with `[BUG] [DEV]`, with the labels `qa` and `bug`, plus `front end` for interface bugs. Close an issue once its fix is on the development branch.

## Wording

- **(owner)** Be concise. Cut anything the pictures or issue titles already say.
- **(owner)** Lead with what matters most to the user. For the stop buttons that was "the stop buttons now actually stop tasks", not how a stopped task is labelled.
- **(owner)** Name the whole condition, not one cause of it. "Disconnected" covers failures; "unplugged" is only something a person does.
- **(owner)** Don't explain the description itself, such as how the pictures were made or when issues get closed.
- **(owner)** Describe normal use. Don't feature extreme cases that nobody runs, in text, pictures or test names. For the video grid, all that needs saying is that from 13 videos on they go in a square grid.
- End a sentence with a colon only when the thing it introduces comes right after it.

## Pictures

- **(owner)** Pictures beat text. Add one wherever something visible changed, as before and after.
- **(owner)** They go in the description, never in comments.
- **(owner)** Show icon changes as a list: `Refresh cameras: [old] → [new]`.
- Show the real interface. The Playwright tests in `freemocap-ui/e2e/` can draw single screens. For "before", run the same test in a copy of the development branch outside `repos/`.
- Don't publish the owner's own recordings. Use the public FreeMoCap sample data for people in video tiles.
- `gh` can't upload pictures. Upload them in a browser signed in to GitHub, through the **edit box of the description**. The new-comment box also gives a link, but it looks as if you are posting comments.
- Uploading there puts the links in the text box. Copy them, leave the page without saving, and set the final text with `gh pr edit --body-file`.
- Look at the finished page. Check that every picture loads and the bullets read well.

## Mac vs Windows

- **(owner)** Say plainly what is new on Mac, what stays the same on Windows, and what **also changes** on Windows. A small table works well.
- Shared code that was reorganized counts as a Windows change, even if it should behave the same.
- Say what has not been tried on Windows, and what to try before merging. In freemocap, link `WINDOWS_CHANGES_TO_TEST.md` and keep it up to date.
- Tests must pass on every system. If behavior is Mac only, a test for it has to switch that behavior on itself. Three skellycam tests passed on a Mac and failed on Linux because they didn't.

## Order of work

1. Check `git status`, the branch and unpushed commits in **every** repo involved.
2. Check whether each repo already has a pull request. Don't assume the pair exists.
3. Run each repo's tests. For Mac-only behavior, also run them with it switched off.
4. Get the owner's yes for each push, and for opening a pull request. Name the repo and branch.
5. Draft both descriptions side by side. Check that no issue, picture or claim is in both.
6. Before each edit, fetch the live text, since the owner may have changed it:

   ```bash
   gh pr view <number> -R freemocap/<repo> --json body --jq .body
   ```

7. After each edit, read it back and compare.
8. After each push, read the automatic tests. Don't call them passed while they are still running.

## Final check

- [ ] Every claim is about a file changed in this repo
- [ ] No issue is in both pull requests
- [ ] Issues are bullets with full titles, under the right area
- [ ] Visible changes have before and after pictures, in the description
- [ ] Merge order is one line, and right
- [ ] Mac vs Windows is explicit, including shared code
- [ ] Nothing repeats, explains itself, or shows off an edge case
- [ ] The page was looked at on GitHub
- [ ] Commit messages are one sentence, with no AI attribution

## What went wrong the first time

| Mistake | What to do instead |
|---|---|
| Opened skellycam's pull request with FreeMoCap's screenshots and tooltip text | Write from that repo's own list of changed files |
| Listed six issues in both | One issue, one pull request |
| Put issue numbers in sentences, then in a row without titles | Bullets that hold only the reference |
| Started with text only | Take the pictures before writing |
| Uploaded pictures through the comment box | Use the description's edit box |
| Featured an unrealistic number of cameras | Show normal use |
| Wrote "unplugging" for every lost connection | Write "disconnected" |
| Put a detail ahead of the stop buttons working | Lead with what the user gets |
| Added notes about the pictures and the issues | Leave them out |
| Found the failing Linux tests only after opening the pull request | Test with the Mac-only behavior switched off first |
