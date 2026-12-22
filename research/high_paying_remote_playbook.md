# Remote job playbook for a new graduate in India

Written 22 December 2026 for US and EU startup roles in product engineering, backend Python, applied AI and associate or technical PM. Links were opened that day unless marked otherwise. Where a number has no source, it says "assumption".

## The market right now

<!-- market:start -->
Counted by script on 2026-12-22 from 92 listings in the target roles.

- Senior, lead or staff in the title: 56 of 92 (61%)
- Junior, associate, intern or new grad in the title: 1 of 92 (1%)
- Location says worldwide, India or Asia: 21 of 92 (23%)
- Location limited to somewhere else: 56 of 92 (61%)
- Asks for 4+ years: 31 of 92 (34%)
- Most named skills: Python 40%, TypeScript 32%, Machine Learning 30%, AWS 30%, PostgreSQL 30%, React 28%, LLMs 27%, AI Agents 26%, Git 25%, Go 17%
<!-- market:end -->

Run `python cli.py research` to count again. The sample is five free sources, so read it as a hint, not a survey.

What this means: most remote posts want someone senior, someone in another country, or both. Few are written for a new graduate in India. The ones that are get crowded. So a good week has fewer applications than you expect and more direct messages.

### Four kinds of "remote"

| What the post says | What it usually means | What to do |
|---|---|---|
| Worldwide, anywhere, async | They already hire across borders | Apply first |
| Remote, no country given | Nobody thought about it | Ask in one line before applying |
| Remote (US), Remote (EU) | Tax or legal limits, sometimes only time zones | Skip, unless it says time zone |
| Hybrid, remote-friendly | An office with some remote days | Skip |

### How a foreign company can hire you

- **Contractor.** You send invoices and handle your own tax. It is quick for them. Deel lists contractor management at $49 a month and Remote at $29 ([Deel](https://www.deel.com/pricing), [Remote](https://remote.com/pricing)).
- **Employer of record (EOR).** A company in India employs you for them, with a local contract and benefits. Deel and Remote both list it from $599 per employee a month, on top of salary. For a junior hire that is a large extra cost, so small startups often start with a contract.
- **Their own Indian company.** Common at larger startups. Normal Indian employment.

If they hesitate, offer the contract route first and say you are open to an EOR later.

## Pay

I found no solid survey of entry-level pay for people in India working for US or EU startups. Two blogs give ranges, and they do not agree:

- $25,000 to $50,000 a year for 1 to 3 years of experience ([OnJob](https://onjob.io/blog/remote-work-from-india-for-us-companies-salary-2026/))
- $20,000 to $35,000 a year for juniors placed through agencies, with direct international roles described as rare ([abhs.in](https://abhs.in/blog/remote-software-developer-salary-india-2026), read as a search summary only)

Treat both as rough. US salaries for the same title are not a guide to what you will be offered.

Negotiating:

1. Ask first: "What range do you have for this role?" Many posts already say.
2. Have two numbers written down before the call: the one you want and the one you would refuse.
3. For contract work, ask for more than the salary equivalent. You pay for your own leave, equipment and quiet months.
4. Before you accept, ask about notice period, paid leave, who owns the code, equipment, payment day and currency, and overlap hours in both summer and winter time.
5. Get it in writing before you start.

**Tax, in general terms.** This is not legal or tax advice. Foreign clients usually count as export of services, and GST registration generally starts to matter at Rs 20 lakh of yearly income ([Xflow](https://www.xflowpay.com/blog/gst-for-freelancers)). India's income tax law was rewritten in 2025, so older section numbers may be out of date. Pay a chartered accountant for one hour before your first invoice. Ask your college about working during the final year too.

## Where to spend time

Best first. The order is my judgement. The closest thing to evidence is Breezy's count of 14.2 million applications in 2025, where referrals turned into hires 8% of the time, four times the rate of any big job board ([Breezy](https://breezy.hr/resources/hiring-reports/source-of-hire-report)). That covers Breezy's own customers, not startups in general.

1. **SVNIT alumni and referrals.** Ask one question first. Ask for the referral after they answer.
2. **Hacker News "Who is hiring".** New thread on the first weekday of the month. Founders post, and many leave an email address. This tool reads it.
3. **YC Work at a Startup.** One profile covers many YC companies ([workatastartup.com](https://www.workatastartup.com)).
4. **Wellfound.** Filter by remote and company size. Message the founder, not only the form.
5. **VC job boards.** Look at the portfolio job pages of funds you know, and filter by remote.
6. **LinkedIn.** Search "Remote" in India, the US, the UK and Germany, posted in the past 24 hours. Apply on the company's own site.
7. **We Work Remotely, Remotive, Jobicy, Arbeitnow.** This tool reads them daily, so do not scroll them by hand.
8. **Otta (Welcome to the Jungle)** and AI job boards such as aijobs.net. Twice a week.
9. **Open source.** One merged fix in a tool a company uses is a better introduction than a cover letter.
10. **Building in public.** One post a week about something you measured. Discord and Slack groups work the same way: answer questions first.
11. **Agensi.** The packages are proof that you ship. Do not expect them to bring interviews by themselves.

## How to apply

- 20 to 30 tailored applications a week. If quality drops, cut the number.
- Lead with proof. The first two sentences are one thing you built and one number.
- Send a link they can open in ten seconds. Open the live demo yourself first, because free hosting falls asleep.
- For the five jobs you want most, record a two-minute video: 20 seconds on who you are, 80 on the closest project, 20 on what you would do first for them.
- Keep one one-page case study: the problem, what you decided, what you measured, what went wrong.
- Follow up after 4 days and after 11. Then stop.

Numbers to compare yourself with (assumption, adjust after 50 applications):

| Step | Expect |
|---|---|
| Tailored application to first reply | 3 to 8% |
| Personal message to reply | 10 to 20% |
| First reply to interview | about half |
| Interviews to one offer | 8 to 15 |

If 50 applications bring no reply, the problem is the target or the first two sentences. Change those before sending more.

## Interviews at US and EU startups

- **Product sense.** "How would you improve this?" Start with who has the problem, then one change, then how you would know it worked. Bring the order book PRD.
- **Code quality.** They read your repo. Expect "why this test?" and "what would you delete?"
- **System design, small scale.** Draw the order book service. Know when SQLite stops being enough.
- **Take-home tasks.** Ask how long it should take and stop there. Write down what you skipped. Turn down unpaid tasks longer than a few hours.
- **Writing.** Remote teams decide in text. Short, complete messages count as part of the interview.
- **Time zones.** Give exact hours, for example "I am online 18:30 to 22:30 India time, which is 8:00 to 12:00 in New York in winter."
- **Group projects.** Say exactly which part was yours. They will ask.
- **AI tools.** Expect to be asked how you use coding assistants and how you check what they write.

## Red flags

The first three come from the US Federal Trade Commission ([job scams](https://consumer.ftc.gov/articles/job-scams), [December 2026 alert](https://consumer.ftc.gov/consumer-alerts/2026/12/avoiding-work-home-scams-holiday-season)).

- They ask you to pay for training, equipment or registration. Stop there.
- They send a cheque and ask you to send part of it back.
- First contact is an unexpected text, WhatsApp or Telegram message about a job.
- The email domain is not the company's. Type the company's site yourself and look for the job there.
- Pay in crypto only, or no written contract.
- They ask for your passport, PAN or bank details before an offer.
- They ask you to run a "test project" from a zip or a private repo. Read it first and run it in a throwaway machine, or refuse.

## 30, 60, 90 days

- **Days 1 to 30.** Run the tool every weekday. 80 applications, 200 messages. One small LLM feature live, with a cost per call and five failure cases written down.
- **Days 31 to 60.** Keep the two messages that got replies and drop the rest. One open-source fix merged. Five mock interviews.
- **Days 61 to 90.** Aim for part-time or contract work that can become full-time after graduation. If you have had fewer than three interviews by day 60, add Indian startups that sell to the US or EU.

## Every weekday, 90 to 120 minutes

1. 10 min: `python cli.py run-all`, read the summary
2. 15 min: Hacker News, Wellfound and YC by hand
3. 40 min: 3 to 5 tailored applications
4. 25 min: 8 to 12 messages, written one at a time
5. 15 min: follow-ups due today
6. 10 min: update the tracker
