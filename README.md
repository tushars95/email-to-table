# Email to table

Volunteers report the people they met by email, each in their own words. This tool reads those emails with a language model, puts the details in a spreadsheet, and sends the doubtful ones to a person.

The hard part is not getting an answer from the model. It is knowing when the answer is wrong. A model can return tidy, valid JSON with a phone number that nobody wrote. So every value is checked against the email it came from before it reaches the table.

> All names, numbers and emails in this repo are made up.

## Example

> this is Asha Nair (VOL019) from the Uppsala centre. On 15 February I met Karin Ek, you can reach her on 070-174 06 21.

| Volunteer | ID | Centre | Recipient | Phone | Date |
| --- | --- | --- | --- | --- | --- |
| Asha Nair | VOL019 | Uppsala | Karin Ek | 070-174 06 21 | 2025-02-15 |

If the phone number in the answer is one digit off, the row goes to a second sheet called "Needs review", with the reason next to it.

## How it works

```mermaid
flowchart LR
    A[Mailbox or .eml files] --> B[Plain text]
    B --> C[Model fills a fixed schema]
    C --> D{Is every value in the email?}
    D -- yes --> E[Reports]
    D -- no --> F[Needs review]
```

- **The model only copies.** It fills a fixed schema and has no tools. Instructions hidden in an email cannot make it do anything else, and a value that is not in the email does not pass.
- **Unclear dates are not guessed.** 3/2/2025 can be 3 February or 2 March, so a person decides.
- **One bad email does not stop the rest.** Results are saved one by one. Run it again and it continues, without paying twice for the same email.
- **The mailbox is opened read-only.** Nothing is marked as read, moved or deleted.
- **Only one mailbox or label is read**, never everything by default, because the text is sent to an outside service.
- **Email text cannot become a spreadsheet formula.**

## Try it

Needs Python 3.10 or later. This runs on the sample emails with simple rules instead of a model, so it needs no account:

```
pip install -e ".[dev]"
email-to-table --folder samples --extractor rules
```

It writes `reports.xlsx`. With a model, set a [Groq API key](https://console.groq.com/keys) as `GROQ_API_KEY` and leave out `--extractor rules`.

To read a mailbox, also set `IMAP_USER` and `IMAP_PASSWORD`. For Gmail this is an app password. The host is Gmail unless you set `IMAP_HOST`.

```
email-to-table --mailbox Reports
```

Keep keys in environment variables, never in the code.

## Does it work?

`python -m evals.run` compares an extractor with hand-written answers for 12 sample emails: free text, tables, attachments, missing details, two phone numbers, a newsletter, and an email that tries to give the model orders.

| | Simple rules | Model |
| --- | --- | --- |
| Read correctly | 7 of 12 | not run yet |
| Accepted | 4 | |
| **Accepted but wrong** | **0** | |
| Sent to a person without need | 4 | |

"Accepted but wrong" matters most, because nobody looks at those rows again. The simple rules never get there, but they send every free-text email to a person. That is the gap a model has to close: `python -m evals.run --extractor groq`.

`pytest` runs the tests. They need no account and make no network calls.

## Limits

- The check proves that a value is in the email, not that it is the right one. If an email has two phone numbers, the model can still pick the wrong one. One of the samples and one of the tests cover this.
- 12 emails show whether something is broken. They do not give a reliable accuracy figure.
- Month names are only read in English.
- The spreadsheet and `reports.db` contain personal data. They are in `.gitignore`. Delete them when you no longer need them.
- I wrote the first version in 2025 as one script. This is a rewrite, made with help from an AI assistant.

## Licence

MIT
