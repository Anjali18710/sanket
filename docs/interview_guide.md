# Explaining Sanket in an interview

Each answer is short and in plain words. Every number comes from the pipeline outputs in `data/processed/`.

## The 30-second pitch
"I built a pipeline that reads every RBI monetary policy decision since 2016. It measures three things: what RBI is signalling, how much of each repo change reaches people's EMIs and FDs, and how accurate RBI's forecasts are. It's Python and SQL on official RBI and MOSPI data, with an Excel model and a website, and it updates after every policy meeting."

## Likely questions

**How do you score tone without AI?**
A published word list in `config/tone_lexicon.json`, with two parts:
- Clear policy phrases, such as "withdrawal of accommodation" (hawkish) or "support growth" (dovish).
- Topic-plus-direction rules: an inflation word plus an "up" word (rising, elevated, pressure) is hawkish; an inflation word plus a "down" word is dovish; the same applies to growth words.

A sentence with more hawkish points is hawkish. Meeting score = (hawkish − dovish) ÷ total sentences.

**How do you know the word list works?**
I drew 200 random sentences. An AI assistant labelled each one hawkish/dovish/neutral; these have not yet been reviewed by a person. Against those labels I report accuracy and Cohen's kappa, which corrects for agreement by chance. The word list rarely gets the direction backwards (about 3-4% of sentences). Most of its errors are calling a sentence neutral when it has a lean, which makes meeting scores more cautious rather than wrong-signed. Be upfront that the labels were AI-drafted; a stronger next step is a second person labelling independently (the `second_labeller` sheet).

**Isn't tone just repeating the stance?**
That's exactly what I tested. In a regression of the next rate change on tone, stance and the latest CPI, tone stayed significant: about +7.5 bps per +0.1 of tone, with a bootstrap 95% CI of 4.5 to 10.7. The share of variation explained rose from 24% to 41%. With 62 meetings, I call it a pattern, not proof.

**How is pass-through measured?**
I split history into rate cycles (runs of moves in one direction). Pass-through = change in the bank rate from the month before the first move to N months after the last move, ÷ total repo change. Measuring per cycle avoids dividing by tiny single moves and avoids overlapping windows.

**Why are some pass-through numbers above 100%?**
The 2016-17 cycle: demonetisation flooded banks with deposits, so they cut rates by more than RBI did. I show this rather than hide it.

**What is EBLR, and why does it matter?**
Since October 2019, new floating retail loans must be linked to an external benchmark (usually the repo rate), so they reset within about 3 months. Half of a move took about 13 months to reach new-loan rates in 2019-20, versus about 4 months in 2022-23.

**How did you score forecasts fairly?**
- Actual quarterly CPI = average of the three monthly year-on-year rates (RBI's convention).
- Ranges are scored at their midpoint.
- GDP uses the base year the forecaster was targeting (the 2011-12 base for forecasts made before the 27 Feb 2026 rebasing).
- The RBI vs. professionals comparison uses only identical targets on identical dates.

**Was RBI better than professional forecasters?**
For CPI they're statistically tied: the mean-absolute-error difference has a 95% CI that includes zero. RBI does better in the current quarter, a small advantage from seeing more data.

**What would you improve?**
- Add daily bond-yield reactions once a licensable data source is available.
- Add individual-bank lending rates.
- Score the minutes separately by member.
- Track real-time GDP vintages (first release vs. latest) for growth forecasts.

**What did you personally do vs. tools?**
Be accurate and specific here: which parts you designed, which you checked, and which you can rebuild yourself. Go through each script once before interviews so you can explain every step.
