# RAG evaluation results

Generated 2026-12-17 15:33. Model `openai/gpt-oss-20b` (temperature 0), retrieval `hybrid` (BM25 + `all-MiniLM-L6-v2`, RRF k=60), top-5 of 596 chunks (150 words, 30 overlap).

**Questions evaluated: 29** (24 answerable, 5 unanswerable). API failures: 0. Uncached LLM requests: 49 (replies reused from cache: 2).

| Metric | Score |
|---|---|
| Retrieval hit-rate (top 5) | 91.7% (22/24) |
| Faithfulness (answers fully supported by retrieved context) | 95.5% (21/22) |
| Unanswerable questions refused | 100.0% (5/5) |
| Answerable questions wrongly refused | 8.3% (2/24) |
| Answer contains expected evidence (string match, informational) | 95.5% (21/22) |

| Latency | mean | median | p95 | n |
|---|---|---|---|---|
| Retrieval (ms) | 100.41 | 52.60 | 273.30 | 29 |
| Answer generation, uncached (s) | 0.94 | 0.57 | 5.08 | 27 |
| Faithfulness judge, uncached (s) | 1.05 | 0.89 | 2.16 | 22 |

Tokens for the 49 uncached LLM calls: 59312 prompt + 13620 completion (completion includes the model's reasoning tokens). Cached replies cost nothing.

## Per question

| # | Question | Expected doc | Retrieved | Refused | Faithful | Answer |
|---|---|---|---|---|---|---|
| 1 | When was Chandrayaan-3 launched? | Chandrayaan-3 | True | False | True | Chandrayaan‑3 was launched on 14 July 2023. |
| 2 | Who was the first Indian in space? | Rakesh Sharma | True | False | True | The first Indian in space was Squadron Leader Rakesh Sharma, who flew aboard the Soviet Soyuz T‑11 on 3 April 1984. |
| 3 | When was Chandrayaan-1 launched? | Chandrayaan-1 | True | False | True | Chandrayaan‑1 was launched on 22 October 2008 at 00:52 UTC from the Satish Dhawan Space Centre. |
| 4 | When did India's second moon mission lift off? | Chandrayaan-2 | True | False | True | India’s second lunar mission, Chandrayaan‑2, lifted off on 22 July 2019. |
| 5 | What is the name of the Chandrayaan-3 rover? | Chandrayaan-3 | True | False | True | The Chandrayaan‑3 rover is named **Pragyan**. |
| 6 | What is the Chandrayaan-3 lander called? | Chandrayaan-3 | True | False | True | The Chandrayaan‑3 lander is called **Vikram**. |
| 7 | When was the Mars Orbiter Mission launched? | Mars Orbiter Mission | True | False | True | The Mars Orbiter Mission was launched on 5 November 2013 by the Indian Space Research Organisation (ISRO). |
| 8 | When did India send a probe to study the Sun? | Aditya-L1 | True | False | True | India sent a probe to study the Sun on 2 September 2023, when the Aditya‑L1 mission was launched aboard PSLV‑C57. |
| 9 | Where in space is Aditya-L1 stationed? | Aditya-L1 | True | False | True | Aditya‑L1 is stationed at the Sun‑Earth Lagrange point L1, in a halo orbit about 1.5 million km (≈930,000 mi) from Earth between the Earth and the Sun. |
| 10 | When was Aryabhata launched? | Aryabhata (satellite) | True | False | True | Aryabhata was launched on 19 April 1975 from Kapustin Yar in the Soviet Union. |
| 11 | Which country helped launch India's first satellite? | Aryabhata (satellite) | True | False | True | The Soviet Union helped launch India’s first satellite, Aryabhata, in 1975. |
| 12 | When was Astrosat launched? | Astrosat | True | False | True | AstroSat was launched on 28 September 2015. |
| 13 | When was XPoSat launched? | XPoSat | True | False | True | XPoSat was launched on 1 January 2024. |
| 14 | Which spacecraft carried Rakesh Sharma to space? | Rakesh Sharma | True | False | True | Rakesh Sharma was carried to space aboard the Soviet Soyuz T‑11 spacecraft. |
| 15 | In which year was ISRO formed? | Indian Space Research Organisation | False | True |  | I don't know. |
| 16 | Where is ISRO's headquarters? | Indian Space Research Organisation | False | True |  | I don't know. |
| 17 | On which island is the Satish Dhawan Space Centre? | Satish Dhawan Space Centre | True | False | True | The Satish Dhawan Space Centre is located on Sriharikota island in the Tirupati district of Andhra Pradesh, India. |
| 18 | When was Vikram Sarabhai born? | Vikram Sarabhai | True | False | True | Vikram Sarabhai was born on 12 August 1919. |
| 19 | When was Satish Dhawan born? | Satish Dhawan | True | False | True | Satish Dhawan was born on 25 September 1920. |
| 20 | How many satellites did PSLV carry in its record launch? | Polar Satellite Launch Vehicle | True | False | True | PSLV carried 104 satellites in its record launch (PSLV‑C37 on 15 February 2017). |
| 21 | What was LVM3 previously called? | LVM3 | True | False | True | LVM3 was previously referred to as the GSLV Mk III. |
| 22 | What service does NavIC provide? | NavIC | True | False | True | NavIC provides a Standard Positioning Service (SPS) for civilian users and a Restricted Service (RS) for authorized military and government users, delivering accurate real‑time positioning, navigation and timing (PNT) within India and its surrounding region. |
| 23 | What is India's human spaceflight programme called? | Gaganyaan | True | False | True | India’s human spaceflight programme is called the **Indian Human Spaceflight Programme (IHSP)**. |
| 24 | Which satellite did SLV-3 place in orbit? | SLV-3 | True | False | False | SLV‑3 successfully placed the Rohini satellite into low‑Earth orbit. |
| 25 | Who won the 2022 World Cup? | (unanswerable) |  | True |  | I don't know. |
| 26 | What is the ticket price to watch a launch from Mars? | (unanswerable) |  | True |  | I don't know. |
| 27 | What was Rakesh Sharma's favourite film? | (unanswerable) |  | True |  | I don't know. |
| 28 | What is the Wi-Fi password at ISRO headquarters? | (unanswerable) |  | True |  | I don't know. |
| 29 | What will Chandrayaan-9 study? | (unanswerable) |  | True |  | I don't know. |

## Judge notes for answers not marked faithful

- **Which satellite did SLV-3 place in orbit?**: Unsupported claim: - “SLV‑3 successfully placed the Rohini satellite into low‑Earth orbit.”     The context states that the SLV‑3 project was capable of launching a 40 kg Rohini satellite into low‑Earth orbit, but it does not explicitly state that the rocket actually placed Rohini in orbit.  VERDICT: NO

Method: an answer counts as a refusal if it says "I don't know". Faithfulness is judged by the same LLM, given the exact context the answer was generated from, for every non-refusal answer. Retrieval hit means a top-5 chunk from the expected document contains the expected evidence string.
