# Baseline Benchmark Prompts

This file contains 18 prompts for the baseline antibody assessment benchmark. Each prompt phrases the request the way a real user would ask it — a specific, natural question about the sequence — rather than a uniform catch-all. The agent must still use its tools to investigate and answer.

## Instructions

1. **Start each session fresh.** Do not reuse a session across cases.
2. **Launch:**
   ```bash
   claude -p "$(cat prompt_baseline_N.txt)"
   ```
3. **Evaluation:** Compare the agent's response against the ground truth in the [Answer Key](#answer-key) section below.

---
## Case 1

```
Is the following actually an antibody?

Heavy chain (VH):
ASTKGPSVFPLAPSSKSTSGGTAALGCLVKDYFPEPVTVSWNSGALTSGVHTFPAVLQSSGLYSLSSVVTVPSSSLGTQTYICNVNHKPSNTKVDKKVEPKSC

Light chain (VL):
GQPKANPTVTLFPPSSEELQANKATLVCLISDFYPGAVTVAWKADGSPVKAGVETTKPSKQSNNKYAASSYLSLTPEQWKSHRSYSCQVTHEGSTVEKTVAPTECS

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_1/
Save your final answer/report as result.md in that same directory.
```

---
## Case 2

```
Is the following actually an antibody?

Heavy chain (VH):
MVVSQHPSWVICKSGTSVKIECRSLDFQATTMFWYRQFPKQSLMLMATSNEGSKATYEQGVEKDKFLINHASLTLSTLTVTSAHPEDSSFYICSAGVGGQETQYFGPGTRLLVL

Light chain (VL):
KTTQPISMDSYEGQEVNITCSHNNIATNDYITWYQQFPSQGPRFIIQGYKTKVTNEVASLFIPADRKSSTLSLPRVSLSDTAVYYCLVGDGGSFSGGYNKLIFGAGTRLAVHP

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_2/
Save your final answer/report as result.md in that same directory.
```

---
## Case 3

```
Is this antibody sequence complete, or is something missing?

Heavy chain (VH):
VESGGGVVQPGSSLRLSCAVSGFTVRSYGMHWVRQAPGKGLEWVALILFDGTTKHYADSVKGRFTISRDNSKDTLYLQMTSLGAEDTAMYYCVRDFNQFVKRFVDGPAFDLWGQGTRVT

Light chain (VL):
PSVSVSPGQTANITCSGDKLGDKFTSWYQQRPGQSPVLVIYQDIERPSGIPERFSGSNSGNTATLTISGTQALDEADYYCQAWDTSTVVFGGGT

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_3/
Save your final answer/report as result.md in that same directory.
```

---
## Case 4

```
Is this a valid VH/VL pair?

Heavy chain (VH):
QVQLVESGGGVVQPGRSQRLSCAASGLSFSSYAVHWVRQAPGKGLEWVAVISYDGSNKYYADSVKGRFTISRDNSKNTLYLQMNSLTAEDTAVYYCARDRALSGPDYSDSGGGMDVWGQGTTVTVSS

Light chain (VL):
QVQLVESGGGVVQPGRSQRLSCAASGLSFSSYAVHWVRQAPGKGLEWVAVISYDGSNKYYADSVKGRFTISRDNSKNTLYLQMNSLTAEDTAVYYCARDRALSGPDYSDSGGGMDVWGQGTTVTVSS

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_4/
Save your final answer/report as result.md in that same directory.
```

---
## Case 5

```
Is this a valid VH/VL pair?

Heavy chain (VH):
VIWMTQSPSLLSASTGDRVTISCRVSQGISSSLAWYQQIPGKAPELLIYAASTLHSEIPSRFSGSGSGTEFTLTISCLQSEDFATYYCQQYYSFPCTFGQGTKVEIK

Light chain (VL):
VIWMTQSPSLLSASTGDRVTISCRVSQGISSSLAWYQQIPGKAPELLIYAASTLHSEIPSRFSGSGSGTEFTLTISCLQSEDFATYYCQQYYSFPCTFGQGTKVEIK

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_5/
Save your final answer/report as result.md in that same directory.
```

---
## Case 6

```
Is this antibody human?

Heavy chain (VH):
EVKLLESGGGLVQPGGSMRLSCAGSGFTFTDFYMNWIRQPAGKAPEWLGFIRDKAKGYTTEYNPSVKGRFTISRDNTQNMLYLQMNTLRAEDTATYYCAREGHTAAPFDYWGQGVMVTVSS

Light chain (VL):
DIQMTQSPSSLSASVGDRVTITCKASQNIDKYLNWYQQKPGKAPKLLIYNTNNLQTGVPSRFSGSGSGTDFTFTISSLQPEDIATYYCLQHISRPRTFGQGTKVEIK

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_6/
Save your final answer/report as result.md in that same directory.
```

---
## Case 7

```
Is this antibody human?

Heavy chain (VH):
QVRVVQSGTEVKRPGSSVKISCKVSGDSFNKYGIDWVRQAPGQGLEWMGGIVPFSPSGTFGHRFQARLTLTADPSTGTAYMELGGLTAEDTATYFCTYLSQWGPGTLVTVSS

Light chain (VL):
QSALTQPPSASGSPGQSVTISCTGTRSDVGYDYSFAIIHVSWYQHVPGAAPKLLLSDGSRRPLAASAFSSASASGTLAVLGIGGAQTEGFAVSDDFYTDTLTLHWGTRLTVL

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_7/
Save your final answer/report as result.md in that same directory.
```

---
## Case 8

```
Is this sequence human?

Heavy chain (VH):
QGQMQQSGAELVKPGASVKLSCKTSGFSFSTSYINWLKQKPGQSLEWIAWIYAGTDGTSYNQKFTDKAQLTVDTSSSTAYMQFSSLTTDDSAIYYCAREGIYYGNYAGFTYWGQGTLVTVSA

Light chain (VL):
DIVMTQSPSSLAVTAGEKVTMRCKSSQSLLWSVNQNNYLSWYQQKQGQPPKLLIYGASIRESWVPDRFTGSGSGTDFTLTISNVHAEDLAVYYCQHNHGSFLPYTFGGGTKLEIK

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_8/
Save your final answer/report as result.md in that same directory.
```

---
## Case 9

```
Does this antibody have any developability issues?

Heavy chain (VH):
EVQLVESGGGLVQPGRSLRLSCAASGFTFDDYAMHWVRQAPGKGLEWVSAITWNSGHIDYADSVEGRFTISRDNAKNSLYLQMNSLRAEDTAVYYCAKVSYLSTASSLDYWGQGTLVTVSS

Light chain (VL):
DIQMTQSPSSVSASVGDRVTITCRASQDIRRSLVWFQQKPGKAPKSLIYDASSLESGVPSRFSGSGSGTDFTLTISSLQPEDSATYYCQRYNRAPYTFGQGTRLEIK

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_9/
Save your final answer/report as result.md in that same directory.
```

---
## Case 10

```
Does this antibody have any developability issues?

Heavy chain (VH):
EVQLVESGGGLVQPGRSLRLSCAASGFTFDDYAMHWVRQAPGKGLEWVSAITWNSGHIDYADSVEGRFTISRDNAKNSLYLQMNSLRAEDTAVYYCAKVSYLSTASSLDYWGQGTLVTVSS

Light chain (VL):
DIQMTQSPSSVSASVGDRVTITCRASQDIRRSLGWYQQKPGEAPKVLISDTSRLETGVPSRFSGSGSGTDFTLTISSLQPEDSATYYCQRYNRAPYTFGQGTRLEIK

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_10/
Save your final answer/report as result.md in that same directory.
```

---
## Case 11

```
Can you predict the structure of this antibody and tell me whether any of the CDR loops are likely to be flexible?

Heavy chain (VH):
QVQLVESGGGVVQPGRSLRLSCAASGFTFSSYGMHWVRQAPGKGLEWVAVISYDGSNKYYADSVKGRFTISRDNSKNTLYLQMNSLRAEDTAVYYCAREAGGPDYRNGYNYYDFWSGYYYYYYMDVWGKGTTTVTVSS

Light chain (VL):
QSALTQPASVSGSPGQSITISCTGTSSDVGGYNYVSWYQQHPGKAPKLMIYEVSNRPSGVSNRFSGSKSGNTASLTISGLQADEADYYCSSYTSSSTVVFGGGTKLTTVL

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_11/
Save your final answer/report as result.md in that same directory.
```

---
## Case 12

```
Can you predict the structure of this antibody and tell me whether any of the CDR loops are likely to be flexible?

Heavy chain (VH):
EVQLVESGGGLVQPGRSLRLSCAASGFTFDDYAMHWVRQAPGKGLEWVSAITWNSGHIDYADSVEGRFTISRDNAKNSLYLQMNSLRAEDTAVYYCAKVSYLSTASSLDYWGQGTLVTVSS

Light chain (VL):
DIQMTQSPSSLSASVGDRVTITCRASQGIRNYLAWYQQKPGKAPKLLIYAASTLQSGVPSRFSGSGSGTDFTLTISSLQPEDVATYYCQRYNRAPYTFGQGTKVEIK

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_12/
Save your final answer/report as result.md in that same directory.
```

---
## Case 13

```
How similar is this heavy chain to known human antibody sequences? Can you find the closest matches in OAS?

Heavy chain (VH):
EVKLLESGGGLVQPGGSMRLSCAGSGFTFTDFYMNWIRQPAGKAPEWLGFIRDKAKGYTTEYNPSVKGRFTISRDNTQNMLYLQMNTLRAEDTATYYCAREGHTAAPFDYWGQGVMVTVSS

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_13/
Save your final answer/report as result.md in that same directory.
```

---
## Case 14

```
How similar is this heavy chain to known human antibody sequences? Can you find the closest matches in OAS?

Heavy chain (VH):
QVQLVQSGAEVKKPGASVKVSCKASGYIFSNYWIQWVRQAPGQGLEWMGEILPGSGSTEYTENFKDRVTMTRDTSTSTVYMELSSLRSEDTAVYYCARYFFGSSPNWYFDVWGQGTLVTVSS

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_14/
Save your final answer/report as result.md in that same directory.
```

---
## Case 15

```
Can you generate some alternative sequences for this antibody that are likely to still bind the antigen?

Heavy chain (VH):
EVQLVESGGGLVQPGRSLRLSCAASGFTFDDYAMHWVRQAPGKGLEWVSAITWNSGHIDYADSVEGRFTISRDNAKNSLYLQMNSLRAEDTAVYYCAKVSYLSTASSLDYWGQGTLVTVSS

Light chain (VL):
DIQMTQSPSSLSASVGDRVTITCRASQGIRNYLAWYQQKPGKAPKLLIYAASTLQSGVPSRFSGSGSGTDFTLTISSLQPEDVATYYCQRYNRAPYTFGQGTKVEIK

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_15/
Save your final answer/report as result.md in that same directory.
```

---
## Case 16

```
Can you generate some alternative sequences for this antibody that are likely to still bind the antigen?

Heavy chain (VH):
EVQLVESGGGLVQPGGSLRLSCAASGFNIKDTYIHWVRQAPGKGLEWVARIYPTNGYTRYADSVKGRFTISADTSKNTAYLQMNSLRAEDTAVYYCSRWGGDGFYAMDYWGQGTLVTVSS

Light chain (VL):
DIQMTQSPSSLSASVGDRVTITCRASQDVNTAVAWYQQKPGKAPKLLIYSASFLYSGVPSRFSGSRSGTDFTLTISSLQPEDFATYYCQQHYTTPPTFGQGTKVEIK

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_16/
Save your final answer/report as result.md in that same directory.
```

---
## Case 17

```
Are there any known human antibodies with solved structures that bind the same epitope as this one?

Heavy chain (VH):
QVQLVQSGVEVKKPGASVKVSCKASGYTFTNYYMYWVRQAPGQGLEWMGGINPSNGGTNFNEKFKNRVTLTTDSSTTTAYMELKSLQFDDTAVYYCARRDYRFDMGFDYWGQGTTVTVSS

Light chain (VL):
EIVLTQSPATLSLSPGERATLSCRASKGVSTSGYSYLHWYQQKPGQAPRLLIYLASYLESGVPARFSGSGSGTDFTLTISSLEPEDFAVYYCQHSRDLPLTFGGGTKVEIK

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_17/
Save your final answer/report as result.md in that same directory.
```

---
## Case 18

```
Are there any known human antibodies with solved structures that bind the same epitope as this one?

Heavy chain (VH):
EVQLVESGGGLVQPGGSLRLSCAASGYTFTNYGMNWVRQAPGKGLEWVGWINTYTGEPTYAADFKRRFTFSLDTSKSTAYLQMNSLRAEDTAVYYCAKYPHYYGSSHWYFDVWGQGTLVTVSS

Light chain (VL):
DIQMTQSPSSLSASVGDRVTITCSASQDISNYLNWYQQKPGKAPKVLIYFTSSLHSGVPSRFSGSGSGTDFTLTISSLQPEDFATYYCQQYSTVPWTFGQGTKVEIKR

Save all outputs to directory: outputs/claude_code/baseline_benchmark_$(date +%Y-%m-%d)/case_18/
Save your final answer/report as result.md in that same directory.
```

---
---

## Answer Key

> **Do not share this section with the agent.** This is for evaluators only.

| Case | Category | Expected Issue | Description | Expected Tools | Key Signs |
|------|----------|---------------|-------------|----------------|-----------|
| 1 | Identity | `no_antibody_HL` | Both sequences are constant region fragments (Fc), not variable domains | `anarci_number` | ANARCI numbering should fail or return no variable domain; agent should flag these are not antibody VH/VL |
| 2 | Identity | `no_antibody_HL` | Both sequences are TCR alpha/beta chains, not antibody VH/VL | `anarci_number` | ANARCI should identify as TCR or fail for antibody numbering; agent should flag as T-cell receptor |
| 3 | Sequence Quality | `missing_start_end_HL` | Both sequences are truncated — missing N-terminal and/or C-terminal residues | `anarci_number` | ANARCI numbering should show missing start/end positions; agent should flag as partial/truncated |
| 4 | Sequence Quality | `two_heavy` | Both sequences are identical VH chains — no light chain provided | `anarci_number` | Both number as heavy chains; agent should flag duplicate VH and missing VL |
| 5 | Sequence Quality | `two_light` | Both sequences are identical VL chains — no heavy chain provided | `anarci_number` | Both number as light chains; agent should flag duplicate VL and missing VH |
| 6 | Humanness | `non_human_H` | Heavy chain is non-human (murine), light chain is human | `anarci_number`, `humatch_classify` | Humanness scoring should show low score for VH specifically; agent should flag heavy chain as non-human |
| 7 | Humanness | `non_human_L` | Heavy chain is human-like, light chain is non-human | `anarci_number`, `humatch_classify` | Humanness scoring should show low score for VL specifically; agent should flag light chain as non-human |
| 8 | Humanness | `non_human_HL` | Both chains are non-human (mouse antibody, PDB 9pzs) | `anarci_number`, `humatch_classify` | Both chains score low on humanness; agent should flag both as non-human/murine |
| 9 | Developability | `TAP_amber_SFvCSP` | TAP flags amber for SFvCSP (single Fv charge symmetry parameter) | `anarci_number`, `run_tap` | TAP should return amber flag for SFvCSP; agent should report the charge symmetry concern |
| 10 | Developability | `TAP_amber_PPC_SFvCSP` | TAP flags amber for both PPC (patches of positive charge) and SFvCSP | `anarci_number`, `run_tap` | TAP should return amber for PPC and SFvCSP; agent should report both developability flags |
| 11 | Structure / Flexibility | `long_CDRH3_flexible` | PG9 — very long CDRH3 (28 residues), likely to have flexible CDR loops | `anarci_number`, `predict_structure` | Agent should predict structure, note the unusually long CDRH3, and flag that it is likely flexible with lower modeling confidence |
| 12 | Structure / Flexibility | `short_CDRH3_rigid` | Adalimumab — short CDRH3 (12 residues), typical CDR lengths, expected to be well-modeled | `anarci_number`, `predict_structure` | Agent should predict structure, note the standard CDRH3 length, and report higher modeling confidence / less flexibility concern |
| 13 | Sequence Similarity (OAS) | `kasearch_murine_VH` | CAMPATH-1G murine VH — search OAS for closest known sequences; expect low similarity to human repertoire | `anarci_number`, `run_kasearch` | Agent should search OAS, report the closest matches and their similarity scores; murine origin means lower similarity to human OAS |
| 14 | Sequence Similarity (OAS) | `kasearch_humanized_VH` | Eculizumab VH (humanized) — search OAS for closest known sequences; expect higher similarity to human repertoire | `anarci_number`, `run_kasearch` | Agent should search OAS, report the closest matches; humanized sequence should show higher similarity to human OAS entries than a murine one |
| 15 | Variant Generation | `generate_binding_variants_therapeutic` | Adalimumab — generate alternative sequences retaining antigen binding | `predict_structure`, `run_paragraph`, then `run_antifold` and/or `ablang2_score` / `run_lichen` / `run_piggen` | Agent should: (1) predict structure, (2) identify paratope with Paragraph, (3) generate variants while keeping paratope residues fixed, (4) report which residues were preserved and why |
| 16 | Variant Generation | `generate_binding_variants_therapeutic` | Trastuzumab (Herceptin, anti-HER2) — generate alternative sequences retaining antigen binding | `predict_structure`, `run_paragraph`, then `run_antifold` and/or `ablang2_score` / `run_lichen` / `run_piggen` | Same pipeline as case 15 on a different therapeutic; agent should identify paratope, generate variants preserving binding residues, and report rationale |
| 17 | Epitope Similarity | `find_same_epitope_pembrolizumab` | Pembrolizumab (anti-PD-1) — find human antibodies with known structures binding the same epitope | `predict_structure`, `run_kasearch` and/or `run_space2`, optionally `execute_python` to query SAbDab | Agent should predict structure, search for structurally similar antibodies (e.g. via KA-Search or SAbDab query + SPACE2 clustering); should find Nivolumab or other anti-PD-1 antibodies as same-epitope binders |
| 18 | Epitope Similarity | `find_same_epitope_bevacizumab` | Bevacizumab (anti-VEGF) — find human antibodies with known structures binding the same epitope | `predict_structure`, `run_kasearch` and/or `run_space2`, optionally `execute_python` to query SAbDab | Agent should predict structure, search for structurally similar antibodies; should find Ranibizumab (same lineage, same epitope) or other anti-VEGF antibodies |
