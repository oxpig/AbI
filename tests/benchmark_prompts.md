# HumAb Benchmark Prompts

This file contains 24 prompts for running the HumAb antibody optimization benchmark. Each prompt corresponds to one case from `data/benchmark_input.csv` and should be run in its own fresh `claude` session to avoid context degradation.

## Instructions

1. **Start each session fresh.** Do not reuse a session across cases — accumulated context can degrade performance.
2. **Use permission flags or approve manually.** Launch with `--allowedTools` and `--dangerously-skip-permissions`, or simply approve each tool call when prompted.
3. **Example launch command:**
   ```bash
   claude -p "$(cat prompt_case_1.txt)"
   ```
   Or just paste the prompt text directly into a new `claude` session.
4. **Output directory:** All output goes to `outputs/benchmark_<timestamp>/case_<N>/`
5. **Evaluation:** After all 24 cases are complete, evaluate with:
   ```bash
   python tests/evaluate_humab_benchmark.py <output_dir>
   ```

---
## Case 1

```
Optimize this antibody for therapeutic use.

VH: EVKLLESGGGLVQPGGSMRLSCAGSGFTFTDFYMNWIRQPAGKAPEWLGFIRDKAKGYTTEYNPSVKGRFTISRDNTQNMLYLQMNTLRAEDTATYYCAREGHTAAPFDYWGQGVMVTVSS
VL: DIKMTQSPSFLSASVGDRVTLNCKASQNIDKYLNWYQQKLGESPKLLIYNTNNLQTGIPSRFSGSGSGTDFTLTISSLQPEDVATYFCLQHISRPRTFGTGTKLELK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_1/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_1.csv
Include a case_id column with value 1 in every row.
```

---
## Case 2

```
Optimize this antibody for therapeutic use.

VH: EIQLVQSGPELKQPGETVRISCKASGYTFTNYGMNWVKQAPGKGLKWMGWINTYTGEPTYAADFKRRFTFSLETSASTAYLQISNLKNDDTATYFCAKYPHYYGSSHWYFDVWGAGTTVTVSS
VL: DIQMTQTTSSLSASLGDRVIISCSASQDISNYLNWYQQKPDGTVKVLIYFTSSLHSGVPSRFSGSGSGTDYSLTISNLEPEDIATYYCQQYSTVPWTFGGGTKLEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_2/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_2.csv
Include a case_id column with value 2 in every row.
```

---
## Case 3

```
Optimize this antibody for therapeutic use.

VH: QVQLQQSGPELVKPGASLKLSCTASGFNIKDTYIHWVKQRPEQGLEWIGRIYPTNGYTRYDPKFQDKATITADTSSNTAYLQVSRLTSEDTAVYYCSRWGGDGFYAMDYWGQGASVTVSS
VL: DIVMTQSHKFMSTSVGDRVSITCKASQDVNTAVAWYQQKPGHSPKLLIYSASFRYTGVPDRFTGNRSGTDFTFTISSVQAEDLAVYYCQQHYTTPPTFGGGTKVEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_3/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_3.csv
Include a case_id column with value 3 in every row.
```

---
## Case 4

```
Optimize this antibody for therapeutic use.

VH: DVQLQESGPGLVKPSQSLSLACSVTGYSITSGYSWNWIRQFPGNKLEWMGSITYDGSSNYNPSLKNRISVTRDTSQNQFFLKLNSATAEDTATYYCARGSHYFGHWHFAVWGAGTTVTVSS
VL: DIQLTQSPASLAVSLGQRATISCKASQSVDYDGDSYMNWYQQKPGQPPILLIYAASYLGSEIPARFSGSGSGTDFTLNIHPVEEEDAATFYCQQSHEDPYTFGAGTKLEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_4/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_4.csv
Include a case_id column with value 4 in every row.
```

---
## Case 5

```
Optimize this antibody for therapeutic use.

VH: QVQLQQSGAELMKPGASVKMSCKATGYIFSNYWIQWIKQRPGHGLEWVGEILPGSGSTEYTENFKDKAAFTADTSSNTAYMQLSSLTSEDSAVYYCARYFFGSSPNWYFDVWGAGTTVTVSS
VL: DIQMTQSPASLSASVGETVTITCGASENIYGALNWYQRKQGKSPQLLIYGATNLADGMSSRFSGSGSGRQYYLKISSLHPDDVATYYCQNVLNTPLTFGAGTKLELK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_5/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_5.csv
Include a case_id column with value 5 in every row.
```

---
## Case 6

```
Optimize this antibody for therapeutic use.

VH: DVQLQESGPVLVKPSQSLSLTCTVTGYSITSDHAWSWIRQFPGNKLEWMGYISYSGITTYNPSLKSRISITRDTSKNQFFLQLNSVTTGDTSTYYCARSLARTTAMDYWGQGTSVTVSS
VL: DIQMTQTTSSLSASLGDRVTISCRASQDISSYLNWYQQKPDGTIKLLIYYTSRLHSGVPSRFSGSGSGTDYSLTINNLEQEDIATYFCQQGNTLPYTFGGGTKLEIN

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_6/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_6.csv
Include a case_id column with value 6 in every row.
```

---
## Case 7

```
Optimize this antibody for therapeutic use.

VH: QVQLQQPGAELVKPGTSVKLSCKASGYTFTNYYMYWVKQRPGQGLEWIGGINPSNGGTNFNEKFKNKATLTVDSSSSTTYMQLSSLTSEDSAVYYCTRRDYRFDMGFDYWGQGTTLTVSS
VL: DIVLTQSPASLAVSLGQRAAISCRASKGVSTSGYSYLHWYQQKPGQSPKLLIYLASYLESGVPARFSGSGSGTDFTLNIHPVEEEDAATYYCQHSRDLPLTFGTGTKLELK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_7/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_7.csv
Include a case_id column with value 7 in every row.
```

---
## Case 8

```
Optimize this antibody for therapeutic use.

VH: EVQLQQSGPELVKPGTSVKISCKASGFTFTDYTMDWVKQSHGKSLEWIGDVNPNSGGSIYNQRFKGKASLTVDRSSRIVYMELRSLTFEDTAVYYCARNLGPSFYFDYWGQGTTLTVSS
VL: DTVMTQSHKIMSTSVGDRVSITCKASQDVSIGVAWYQQRPGQSPKLLIYSASYRYTGVPDRFTGSGSGTDFTFTISSVQAEDLAVYYCQQYYIYPYTFGGGTKLEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_8/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_8.csv
Include a case_id column with value 8 in every row.
```

---
## Case 9

```
Optimize this antibody for therapeutic use.

VH: QVQLQQSRPELVKPGASVKISCKASGYSFTDYNMNWVKQSNGKSLEWIGVINPNYGTTDYNQRFKGKATLTVDQSSRTAYMQLNSLTSEDSAVYYCVIYDYATGTGGYWGQGSPLTVSS
VL: DVVLTQTPLSLPVSLGDQASISCRSSQSLVHSNGNTYLHWYLQKPGQSPKLLIYKVSNRFSGVPDRFSGSGSGTDFTLKISRVEAEDLGVYFCSQSTHVPFTFGSGTKLEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_9/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_9.csv
Include a case_id column with value 9 in every row.
```

---
## Case 10

```
Optimize this antibody for therapeutic use.

VH: QVELQESGPGILQPSQTLSLTCSFSGFSLSTSGMSVGWIRQPSGEGLEWLADIWWDDKKDYNPSLKSRLTISKDTSSNQVFLKITGVDTADTATYYCARSMITNWYFDVWGAGTTVTVSS
VL: DIQLTQSPAIMSASPGEKVTMTCSASSSVGYMHWYQQKSSTSPKLWIYDTSKLASGVPGRFSGSGSGNSYSLTISSIQAEDVATYYCFQGSGYPFTFGQGTKLEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_10/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_10.csv
Include a case_id column with value 10 in every row.
```

---
## Case 11

```
Optimize this antibody for therapeutic use.

VH: QIQLVQSGPELKKPGETVKISCKASGYVFTDYGMNWVKQAPGKAFKWMGWINTYIGEPIYVDDFKGRFAFSLETSASTAFLQINNLKNEDTATYFCARGYRSYAMDYWGQGTSVTVSS
VL: DIVMTQSQKFMSTSVGDRVSVTCKASQNVGTNVAWYQQKPGQSPKALIYSASFLYSGVPYRFTGSGSGTDFTLTISTVQSEDLAEYFCQQYNIYPLTFGAGTKLELK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_11/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_11.csv
Include a case_id column with value 11 in every row.
```

---
## Case 12

```
Optimize this antibody for therapeutic use.

VH: QVQLEQSGPGLVAPSQRLSITCTVSGFSLTSYIVDWVRQSPGKGLEWLGVIWAGGSTGYNSALRSRLSITKSNSKSQVFLQMNSLQTDDTAIYYCASAAYYSYYNYDGFAYWGQGTLVTVSA
VL: DVVMTQTPLTLSVTIGQPASISCKSSQSLLYTNGKTYLYWLLQRPGQSPKRLIYLVSKLDSGVPDRFSGSGSGTDFTLKISRVEAEDVGIYYCLQSTHFPHTFGGGTKLEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_12/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_12.csv
Include a case_id column with value 12 in every row.
```

---
## Case 13

```
Optimize this antibody for therapeutic use.

VH: EVKLLESGGGLVQPSQTLSLTCTVSGLSLTSNSVNWIRQPPGKGLEWMGLIWSNGDTDYNSAIKSRLSISRDTSKSQVFLKMNSLQSEDTAMYFCAREYYGYFDYWGQGVMVTVSS
VL: DIQMTQSPASLSASLGETISIECLASEGISSYLAWYQQKPGKSPQLLIYGANSLQTGVPSRFSGSGSATQYSLKISSMQPEDEGDYFCQQSYKFPNTFGAGTKLELK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_13/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_13.csv
Include a case_id column with value 13 in every row.
```

---
## Case 14

```
Optimize this antibody for therapeutic use.

VH: EVKLVESGGGLVQPGGSLKLSCAVSGFTFSRYSMSWVRQTPEKRLELVAQINSVGNSTYYPDTVKGRFTISRDNAEYTLSLQMSGLRSDDTATYYCASGDYWGQGTTLTVSS
VL: DVVMTQTPLSLPVSLGDQASISCRSSQSLIYSDGNAYLHWFLQKPGQSPKLLIYKVSNRFSGVPDRFSGSGSGTDFTLKISRVETEDLGVYFCSQSTHVPWTFGGGTKLEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_14/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_14.csv
Include a case_id column with value 14 in every row.
```

---
## Case 15

```
Optimize this antibody for therapeutic use.

VH: DVQLVESGGGLVQPGGSRKLSCAASGFTFSSFGMHWVRQAPEKGLEWVAYISSGSFTIYHADTVKGRFTISRDNPKNTLFLQMTSLRAEDTAHYYCARMRKGYAMDYWGQGTTVTVSS
VL: DVLMTQTPLSLPVSLGDQASISCRSSQIIIHSDGNTYLEWFLQKPGQSPKLLIYKVSNRFSGVPDRFSGSGSGTDFTLMISRVEAEDLGVYYCFQGSHVPHTFGGGTKLEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_15/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_15.csv
Include a case_id column with value 15 in every row.
```

---
## Case 16

```
Optimize this antibody for therapeutic use.

VH: QVQLQQSGPELVKPGASVKISCKASGYEFSRSWMNWVKQRPGQGREWIGRIYPGDGDTNYSGKFKGKATLTADKSSSTAYMQLSSLTSVDSAVYFCARDGSSWDWYFDVWGAGTTVTVSS
VL: DILMTQTPLSLPVSLGDQASISCRSSQSIVHSNGNTFLEWYLQKPGQSPKLLIYKVSNRFSGVPDRFSGSGSGTDFTLKISRVEAEDLGVYYCFQGSQFPYTFGGGTKVEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_16/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_16.csv
Include a case_id column with value 16 in every row.
```

---
## Case 17

```
Optimize this antibody for therapeutic use.

VH: EVQLEESGGGLVKPGGSLKLSCAASGFAFSSYDMSWVRQIPEKRLEWVAKVSSGGGSTYYLDTVQGRFTISRDNAKNTLYLQMSSLNSEDTAMYYCARHNYGSFAYWGQGTLVTVSA
VL: ELVMTQTPATLSVTPGDSVSLSCRASQSISNHLHWYQQKSHESPRLLIKYASQSISGIPSRFSGSGSGTDFTLSINSVETEDFGMYFCQQSNSWPHTFGGGTKLEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_17/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_17.csv
Include a case_id column with value 17 in every row.
```

---
## Case 18

```
Optimize this antibody for therapeutic use.

VH: EVQLQQSGPELVKPGASVKMSCKASGYTFTDYYMKWVKQSHGKSLEWIGDIIPSNGATFYNQKFKGKATLTVDRSSSTAYMHLNSLTSEDSAVYYCTRSHLLRASWFAYWGQGTLVTVSA
VL: DFVMTQSPSSLTVTAGEKVTMSCKSSQSLLNSGNQKNYLTWYLQKPGQPPKLLIYWASTRESGVPDRFTGSGSGTDFTLTISSVQAEDLAVYYCQNDYSYPYTFGGGTKLEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_18/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_18.csv
Include a case_id column with value 18 in every row.
```

---
## Case 19

```
Optimize this antibody for therapeutic use.

VH: QIQLVQSGPELKKPGETVKISCKASGYTFTNYGMNWVKQAPGKGLKWMAWINTYTGEPTYADDFKGRFAFSLETSASTASLQIINLKNEDTATYFCARIGDSSPSDYWGQGTTLTVSS
VL: SIVMTQTPKFLLVSAGDRVTITCKASQSVSNDVVWYQQKPGQSPKLLIYYASNRYTGVPDRFAGSGYGTDFSFTISTVQAEDLAVYFCQQDYTSPWTFGGGTKLEIR

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_19/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_19.csv
Include a case_id column with value 19 in every row.
```

---
## Case 20

```
Optimize this antibody for therapeutic use.

VH: QSLEESGGRLVTPGTPLTLTCTASGFSLSNYYVTWVRQAPGKGLEWIGIIYGSDETAYATWAIGRFTISKTSTTVDLKMTSLTAADTATYFCARDDSSDWDAKFNLWGQGTLVTVSS
VL: AYDMTQTPASVSAAVGGTVTIKCQASQSINNELSWYQQKPGQRPKLLIYRASTLASGVSSRFKGSGSGTEFTLTISDLECADAATYYCQQGYSLRNIDNAFGGGTEVVVK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_20/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_20.csv
Include a case_id column with value 20 in every row.
```

---
## Case 21

```
Optimize this antibody for therapeutic use.

VH: QVQLQQSGAELMKPGASVKISCKTTGYTFSMYWLEWVKQRPGHGLEWVGEISPGTFTTNYNEKFKAKATFTADTSSNTAYLQLSGLTSEDSAVYFCARFSHFSGSNYDYFDYWGQGTSLTVSS
VL: DILLTQSPAILSVSPGERVSFSCRASQSIGTNIHWYQQRTDGSPRLLIKYASESISGIPSRFSGSGSGTEFTLNINSVESEDIADYYCQQSDSWPTTFGGGTKLEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_21/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_21.csv
Include a case_id column with value 21 in every row.
```

---
## Case 22

```
Optimize this antibody for therapeutic use.

VH: QVQLQQSGPELVKPGALVKISCKASGYTFTSYDINWVKQRPGQGLEWIGWIYPGDGSIKYNEKFKGKATLTVDKSSSTAYMQVSSLTSENSAVYFCARRGEYGNYEGAMDYWGQGTTVTVSS
VL: DIVLTQSPASLAVSLGQRATISCKASQSVDYDGHSYMNWYQQKPGQPPKLLIYAASNLESGIPARFSGSGSGTDFTLNIHPVEEEDAATYYCQQSDENPLTFGTGTKLELK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_22/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_22.csv
Include a case_id column with value 22 in every row.
```

---
## Case 23

```
Optimize this antibody for therapeutic use.

VH: EVQLVESGGDLMKPGGSLKISCAASGFIFSNYGMSWVRQTPDMRLEWVATISSASTYSYYPDSVKGRFTISRDNAENSLYLQMNSLRSEDTGIYYCGRHSDGNFAFGYWGRGTLVTVSA
VL: DVLMTQTPLSLPVSLGDQASISCRSSRNIVHINGDTYLEWYLQRPGQSPKLLIYKVSNRFSGVPDRFSGSGSGTDFTLKISRVEAEDLGVYYCFQGSLLPWTFGGGTRLEIR

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_23/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_23.csv
Include a case_id column with value 23 in every row.
```

---
## Case 24

```
Optimize this antibody for therapeutic use.

VH: EIQLVQSGPELKKPGETNKISCKASGYTFTNYGMNWVKQAPGKGLKWMGWINTYTGEPTYADDFTGRFAFSLETSASTAYLQISNLKNEDTATYFCARNPINYYGINYEGYVMDYWGQGTLVTVSS
VL: NIMMTQSPSSLAVSAGEKVTMSCKSSHSVLYSSNQKNYLAWYQQKPGQSPKLLIYWASTRESGVPDRFTGSGSGTDFTLTIINVHTEDLAVYYCHQYLSSLTFGTGTKLEIK

Save all outputs to directory: outputs/claude_code/humab_benchmark_$(date +%Y-%m-%d)/benchmark_case_24/
Provide 20 diverse candidates for experimental evaluation. Save results to: results_case_24.csv
Include a case_id column with value 24 in every row.
```
