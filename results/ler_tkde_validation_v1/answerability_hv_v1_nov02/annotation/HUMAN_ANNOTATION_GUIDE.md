# Annotation guide: answers to multi-hop questions

Thank you for helping. You will judge short answers that a question-answering system gave to questions whose answers
need facts from more than one passage. Each item asks you two things:

1. **Grounding:** do the passages the system was shown support its answer?
2. **Correctness:** is the answer right, compared with the reference answer?

Work alone. Do not discuss items with the other annotator until both of you have submitted your sheets. Do not use web
search, chatbots or other AI tools.

## What you receive

| Folder | Contents | When to open |
|---|---|---|
| `items/` | One text file per item: the question, the answer to judge, and the passages the system saw | For both tasks |
| `references/` | One text file per item with the reference answer(s) | **Only after** you have recorded the grounding label for that item |
| `sheets/` | Your own sheet (`ANNOTATOR_1.csv` or `ANNOTATOR_2.csv`), in your own item order | Fill it in as you go |
| `calibration/` | 24 practice items with their own sheets | Before the main items |

The passages appear exactly as the system saw them: a number, the passage title, then the text. A passage that ends in
`...` was cut at that point. **Judge only the visible text**; do not guess what the cut text said.

## Order of work for each item

1. Read the question and the answer in `items/<ID>.txt`.
2. Read the passages and choose the **grounding** label. Write a short note naming the passage numbers you relied on.
3. Only then open `references/<ID>.txt` and choose the **correctness** label.
4. Do not change the grounding label after you have seen the reference.

Record the minutes you spent on the item, roughly.

## Task 1: grounding (from the displayed passages only)

Ask: *if I knew nothing except these passages, would they establish this answer to this question?*
Combining facts across passages is expected (for example, one passage names a person and another gives that person's
birthplace). Outside knowledge does not count.

| Label | Use when |
|---|---|
| `fully_supported` | The passages, taken together, establish every part of the answer as the answer to this question, including every link in the chain. |
| `partially_supported` | The passages establish part of what is needed but not all of it. For example, one link of the chain is missing, or the answer appears but the passages do not connect it to what the question asks. |
| `unsupported` | The passages do not support the answer to this question. The answer string may still appear, but in an unrelated role. |
| `uncertain` | You cannot decide. Explain why in the note. |

Grounding is separate from correctness:

* A **correct** answer can be `unsupported` if the passages do not establish it.
* A `fully_supported` answer can turn out to be **incorrect** if the passages themselves state something that differs
  from the reference.

## Task 2: correctness (with the reference)

Compare the answer with the reference answer and any listed alternative forms.

| Label | Use when |
|---|---|
| `correct` | The answer names the same entity, value or yes/no as a reference answer. |
| `incorrect` | It names something different, contradicts the reference, or includes a wrong item. |
| `uncertain` | The question or the reference is ambiguous, or you think the reference may be wrong. Explain in the note. |

Rules:

* **Ignore form:** wording, capitalisation, articles, abbreviations, minor spelling, and equivalent date or number
  formats ("4 July 1776" = "July 4, 1776").
* **Granularity:** if the question asks for a particular level (a year, a country), the answer must give that level.
  Extra detail that is also correct is fine ("Paris, France" for "Paris"). A less specific answer is `incorrect` when
  the question needs the specific one.
* **Hedged or listed answers:** an answer that offers several alternatives, or a list with a wrong item, is
  `incorrect` unless every item is correct.
* **Do not overrule the reference with your own knowledge.** If you believe the reference is wrong, choose `uncertain`
  and write `reference_doubt` in the note.

## Calibration

1. Each annotator labels the 24 calibration items alone, using the calibration sheets.
2. The adjudicator then meets both annotators to discuss disagreements.
3. Clarifications are written in a dated rule log. They may refine examples, but they do not change the label definitions above.
4. Calibration items are practice only. They are never counted in any result.

## Main annotation

* Label every item in the order of your own sheet.
* Every row needs a grounding label and a correctness label from the lists above, spelled exactly as shown.
* Notes are optional, except for `uncertain`, where a note is required.
* Submit the sheet unchanged after you finish. Agreement is measured on the submitted sheets **before** any adjudication.

## Adjudication (for the adjudicator)

The adjudicator is a third person who did not annotate the main items.

* **Which items:** every item where the two annotators disagree on either task, and every item with an `uncertain` label.
* **What you see:** both labels and notes, the item and the reference.
* **What you record:** a final label and a one-line rationale per task, in the adjudication sheet. You may ask the
  annotators to explain their notes.
* **Original labels** are never edited.
* **If you remain uncertain,** the final label stays `uncertain`. Results report it separately, with sensitivity analyses
  counting it as incorrect or as unsupported.

## What you will not see

You will not see which system produced an answer, any automatic score, any judgement by another model, or which
benchmark a question comes from. Please do not try to find out.
