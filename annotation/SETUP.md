# Pilot labelling: setup and instructions

This was the plan for a group of annotators. In the end one person did the project: an AI drafted the labels
and the author checked the test set, so the published scores do not come from several independent annotators.

## Set up (once)

1. Double-click `install-label-studio.bat` and wait until it says **Done**. Skip this if it is already installed.
2. Double-click `start-label-studio.bat`. Keep that window open while you work. The first start can take a few minutes.
3. Open http://localhost:8080, click **Sign up**, and choose any e-mail and password. They stay on this computer.
4. Double-click `create-projects.bat`. Type the same e-mail and password, then the annotators' names.

You now have one project per annotator, named `Pilot - <name>`.

## Who labels what

| File | Messages | Who |
|---|---:|---|
| `pilot_core_150.json` | 150 English and Hinglish | everyone |
| `pilot_tamil_25.json` | 25 Tamil-English | people who understand Tamil (at least 2) |
| `pilot_telugu_25.json` | 25 Telugu-English | people who understand Telugu (at least 2) |

`create-projects.bat` asks who understands Tamil and Telugu and loads the right files.

**Never show annotators `pilot_key_DO_NOT_SHARE.csv`.** It contains the source labels.

## Label

1. Read the Annotation Guidelines first (ask the project owner for them; they are not in this repository).
2. Open your own project and click **Label All Tasks**.
3. Click a tactic (or press its key, 1-9 and 0), then drag over the words that prove it. Repeat for each tactic.
   If no tactic is present, highlight nothing.
4. Choose the verdict and confidence. Language and script are already filled in.
5. Click **Submit**.

Rules: work alone, use no AI tools, do not open links or call numbers, and do not open anyone else's project.
Some messages contain threats or blackmail; you may stop at any time.

## Export

When everyone has finished, for each project: **Export** > **JSON** > save as
`annotation/exports/<name>.json`.

## If the annotators are on different computers

Copy the `annotation` folder to each computer **without** `.venv`, `ls_data` and `pilot_key_DO_NOT_SHARE.csv`.
Install Python, then follow "Set up". Each person sends back their exported JSON.

## Recreate the sample

`python scripts/sample_pilot.py` draws the same 200 messages again. Do not change the sample after labelling starts.
