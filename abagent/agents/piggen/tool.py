"""p-IgGen — generative paired antibody language model (de novo / conditional VH+VL)."""

import os
import subprocess
import sys
import uuid
from pathlib import Path


def _piggen_domains(sequence: str):
    """Number a p-IgGen output with ANARCI in a single pass.

    Returns (domains, seq_note). `domains` is one dict per V domain found:
    {"chain_type", "seq", "complete", "reason"}. `seq_note` reports a
    sequence-level problem ("" if none).

    Completeness is checked per domain from conserved positions only — the
    cysteines at IMGT 23/104 and the J motif at 118 — because span-based checks
    are meaningless per domain on a concatenated pair, where the heavy domain's
    "unaligned tail" is the whole light chain. Coverage is therefore checked
    once for the whole sequence instead, by summing the domain spans.

    This matters because sampling at temp >= 1.2 occasionally yields a chain
    that degenerates part-way through the framework, and ANARCI happily numbers
    the intact N-terminal half as a domain — so getting a hit is not enough.
    """
    try:
        import anarci
        numbering, details, _ = anarci.anarci([("piggen", sequence)])
    except Exception as exc:
        return [], f"ANARCI failed: {exc}"

    if not numbering or not numbering[0]:
        return [], "ANARCI does not number this as an antibody V domain"

    domains, covered = [], 0
    for domain, detail in zip(numbering[0], details[0] or []):
        detail = detail or {}
        pos = {r[0][0]: r[1] for r in domain[0] if r[1] != "-"}
        complete, reason = True, ""
        if pos.get(23) != "C" or pos.get(104) != "C":
            complete, reason = False, "missing a conserved cysteine (IMGT 23 / 104)"
        elif pos.get(118) not in ("F", "W"):
            complete, reason = False, (f"no J motif at IMGT 118 (found {pos.get(118)!r}) "
                                       f"— truncated or degenerate")
        start = detail.get("query_start", 0)
        end = detail.get("query_end", len(sequence))
        domains.append({
            "chain_type": detail.get("chain_type"),
            "seq": "".join(r[1] for r in domain[0] if r[1] != "-"),
            "start": start,
            "end": end,
            "complete": complete,
            "reason": reason,
        })
        covered += end - start

    unnumbered = len(sequence) - covered
    seq_note = (f"{unnumbered} residues fall outside any numbered V domain"
                if unnumbered > 10 else "")
    return domains, seq_note


def _piggen_chain_complete(sequence: str, expect: str):
    """Check a generated single chain is a complete V domain of type `expect`.

    `expect` is "H" or "L". Returns (ok, reason).
    """
    domains, seq_note = _piggen_domains(sequence)
    if not domains:
        return False, seq_note or "ANARCI does not number this as an antibody V domain"

    wanted = ("H",) if expect == "H" else ("K", "L")
    for domain in domains:
        if domain["chain_type"] not in wanted:
            continue
        if not domain["complete"]:
            return False, domain["reason"]
        if seq_note:
            return False, seq_note
        return True, ""

    return False, (f"no {expect} domain found "
                   f"(ANARCI chain types: {[d['chain_type'] for d in domains]})")


def execute_run_piggen(heavy: str = None, light: str = None, n: int = 10,
                       temperature: float = 1.2, developable: bool = False,
                       top_p: float = 0.95, bottom_n_percent: int = None,
                       initial_sequence: str = None, backwards: bool = False,
                       device: str = None) -> dict:
    """Generate or score antibody sequences with p-IgGen.

    Modes, dispatched by which chains are supplied:
        heavy only -> generate n light chains for that heavy
        light only -> generate n heavy chains for that light
        neither    -> de novo paired generation
        both       -> score the pair (mean per-token log-likelihood)

    The supplied chain is preserved verbatim — it is the prompt — while the
    generated partner chain is de novo, CDRs included.

    bottom_n_percent discards the worst sequences by model likelihood, but
    upstream applies it to de novo generation only, and even there only when
    n >= 100; left as None it takes the CLI default (5). initial_sequence and
    backwards apply to de novo generation only too. Passing any of them where
    they are inert produces a note rather than silent nothing.

    Inputs are rejected, not coerced, if they contain anything outside the
    model's 26-token vocabulary — it has no unk token, so stray characters are
    silently dropped instead of raising.
    """
    try:
        import math
        from datetime import datetime
        output_dir = f"piggen_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        Path(output_dir).mkdir(exist_ok=True, parents=True)

        venv_bin = os.path.dirname(sys.executable)
        notes = []
        output_file = None

        # p-IgGen's tokenizer is 26 tokens of uppercase amino acids with NO unk
        # token, so anything outside it is silently dropped instead of raising —
        # a lowercase or ambiguity-coded input would be scored/prompted as if the
        # offending residues were simply absent. Reject rather than coerce.
        piggen_vocab = set("ACDEFGHIKLMNPQRSTVWYBZ")
        for arg_name, seq in (("heavy", heavy), ("light", light),
                              ("initial_sequence", initial_sequence)):
            if not seq:
                continue
            body = seq[1:] if (arg_name == "initial_sequence" and seq.startswith(("1", "2"))) else seq
            offending = sorted(set(body) - piggen_vocab)
            if offending:
                return {"success": False,
                        "error": f"{arg_name} contains characters outside p-IgGen's vocabulary: "
                                 f"{offending}. The tokenizer has no unk token, so these would be "
                                 f"silently dropped rather than rejected."}

        if heavy and light:
            # Score an existing pair. p-IgGen was trained on heavy+light
            # concatenated with no separator, and its 26-token vocabulary has no
            # unk token — a separator character is silently dropped rather than
            # rejected, so write the bare concatenation.
            likelihood_cmd = os.path.join(venv_bin, "piggen_likelihood")
            if not os.path.exists(likelihood_cmd):
                return {"success": False, "error": f"piggen_likelihood not found at {likelihood_cmd}"}
            seq_file = os.path.join(output_dir, "input_pair.txt")
            with open(seq_file, 'w') as f:
                f.write(f"{heavy}{light}\n")
            ll_output = os.path.join(output_dir, "log_likelihoods.txt")
            cmd = [likelihood_cmd, "--sequence_file", seq_file,
                   "--output_file", ll_output, "--batch_size", "1"]
            if developable:
                cmd.append("--developable")
            if device:
                cmd.extend(["--device", device])
            mode = "likelihood"
        else:
            piggen_cmd = os.path.join(venv_bin, "piggen_generate")
            if not os.path.exists(piggen_cmd):
                return {"success": False, "error": f"piggen_generate not found at {piggen_cmd}"}

            output_file = os.path.join(output_dir, "generated_sequences.txt")
            # --separate_chains is deliberately NOT passed. Upstream honours it
            # only for de novo generation, and there it iterates the
            # (VH_list, VL_list) tuple writing seq[0] + ", " + seq[1]
            # (piggen/cli.py:151) — which mislabels the chains and silently
            # drops every sequence past the first two, whatever n is. We split
            # VH/VL with ANARCI ourselves instead.
            cmd = [piggen_cmd, "--output_file", output_file,
                   "--n_sequences", str(n), "--temp", str(temperature),
                   "--top_p", str(top_p)]
            if developable:
                cmd.append("--developable")
            if device:
                cmd.extend(["--device", device])
            if bottom_n_percent is not None:
                cmd.extend(["--bottom_n_percent", str(int(bottom_n_percent))])

            if heavy:
                heavy_file = os.path.join(output_dir, "input_heavy.txt")
                with open(heavy_file, 'w') as f:
                    f.write(heavy + '\n')
                cmd.extend(["--heavy_chain_file", heavy_file])
                mode = "heavy_to_light"
            elif light:
                # generate_heavy_chain() reverses internally and --backwards is
                # ignored on this branch upstream, so it is not passed.
                light_file = os.path.join(output_dir, "input_light.txt")
                with open(light_file, 'w') as f:
                    f.write(light + '\n')
                cmd.extend(["--light_chain_file", light_file])
                mode = "light_to_heavy"
            else:
                mode = "de_novo"
                if backwards:
                    cmd.append("--backwards")
                if initial_sequence:
                    prompt = initial_sequence
                    if prompt.startswith(("1", "2")):
                        pass  # already a raw p-IgGen prompt — leave it alone
                    elif backwards:
                        # backwards generation runs C->N and the decode reverses
                        # the whole string again, so the seed has to go in
                        # reversed for it to come out as the light-chain
                        # C-terminus (cf. model.generate_heavy_chain)
                        prompt = "2" + prompt[::-1]
                    else:
                        # upstream discards any generation whose prompt lacks a
                        # start token (piggen/utils.py:8)
                        prompt = "1" + prompt
                    cmd.extend(["--initial_sequence", prompt])

            if bottom_n_percent is not None:
                if mode != "de_novo":
                    # generate_light_chain/generate_heavy_chain call model.generate()
                    # without discard_bottom_n_percent, so the flag is inert on the
                    # conditional branches whatever n is
                    notes.append(f"bottom_n_percent={bottom_n_percent} has no effect in "
                                 f"{mode}: upstream applies it to de novo generation only")
                elif n < 100:
                    notes.append(f"bottom_n_percent={bottom_n_percent} has no effect: "
                                 f"upstream requires n >= 100 (n={n})")

        # generation is roughly linear in n and this runs on CPU here, so a fixed
        # 10-minute cap would spuriously time out the n>=100 runs that
        # bottom_n_percent actually requires
        timeout_s = 600 if mode == "likelihood" else max(600, 20 * n)
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)

        if result.returncode != 0:
            return {"success": False, "error": f"piggen failed: {result.stderr}"}

        if mode == "likelihood":
            content = ""
            log_likelihood = None
            if os.path.exists(ll_output):
                with open(ll_output) as f:
                    content = f.read().strip()
            if content:
                # each line is "<sequence>, <score>"
                try:
                    log_likelihood = float(content.rsplit(",", 1)[-1].strip())
                except (IndexError, ValueError):
                    notes.append(f"could not parse a score from {ll_output!r}")
            return {
                "success": True,
                "mode": mode,
                "developable": developable,
                # mean per-token log-likelihood with start/end/pad tokens masked
                # (piggen/model.py uses cross_entropy(reduction="mean")), so it is
                # length-normalised and comparable across sequences of any length
                "log_likelihood": log_likelihood,
                "perplexity": math.exp(-log_likelihood) if log_likelihood is not None else None,
                "log_likelihoods_raw": content,
                "notes": notes,
                "output_dir": os.path.abspath(output_dir)
            }

        raw_lines = []
        if output_file and os.path.exists(output_file):
            with open(output_file) as f:
                raw_lines = [l.strip() for l in f if l.strip()]

        sequences = []
        for line in raw_lines:
            if mode == "heavy_to_light":
                # upstream writes "<input index>, <generated light chain>"
                generated = line.split(",", 1)[1].strip() if "," in line else line
                entry = {"heavy": heavy, "light": generated, "generated": "light"}
                ok, reason = _piggen_chain_complete(generated, "L")
                if not ok:
                    entry["validity_warning"] = reason
                sequences.append(entry)
            elif mode == "light_to_heavy":
                generated = line.split(",", 1)[1].strip() if "," in line else line
                entry = {"heavy": generated, "light": light, "generated": "heavy"}
                ok, reason = _piggen_chain_complete(generated, "H")
                if not ok:
                    entry["validity_warning"] = reason
                sequences.append(entry)
            else:
                domains, seq_note = _piggen_domains(line)
                entry = {"sequence": line, "generated": "both"}
                problems = [seq_note] if seq_note else []

                heavy_d = next((d for d in domains if d["chain_type"] == "H"), None)
                light_d = next((d for d in domains if d["chain_type"] in ("K", "L")), None)
                if heavy_d and light_d:
                    # Split the raw string at the boundary rather than rebuilding
                    # each chain from its numbered residues: ANARCI leaves the odd
                    # junction residue unnumbered, and rebuilding would drop it, so
                    # heavy + light would no longer reconstruct the model's output.
                    first = min((heavy_d, light_d), key=lambda d: d["start"])
                    cut = first["end"]
                    keys = ("heavy", "light") if first is heavy_d else ("light", "heavy")
                    entry[keys[0]], entry[keys[1]] = line[:cut], line[cut:]
                else:
                    for label, hit in (("heavy", heavy_d), ("light", light_d)):
                        if hit is None:
                            problems.append(f"no {label} domain resolved")
                        else:
                            entry[label] = hit["seq"]

                for label, hit in (("heavy", heavy_d), ("light", light_d)):
                    if hit is not None and not hit["complete"]:
                        problems.append(f"{label}: {hit['reason']}")
                if problems:
                    entry["validity_warning"] = "; ".join(problems)
                sequences.append(entry)

        if len(sequences) < n:
            notes.append(f"{len(sequences)}/{n} sequences returned — p-IgGen discards "
                         f"generations that fail its start/end-token validation")

        return {
            "success": True,
            "mode": mode,
            "n_requested": n,
            "n_generated": len(sequences),
            "temperature": temperature,
            "top_p": top_p,
            "developable": developable,
            "sequences": sequences,
            "notes": notes,
            "output_dir": os.path.abspath(output_dir)
        }

    except subprocess.TimeoutExpired as exc:
        return {"success": False,
                "error": f"Timeout - p-IgGen took longer than {exc.timeout:.0f}s"}
    except ImportError:
        return {"success": False, "error": "p-IgGen not installed. Install with: pip install git+https://github.com/oxpig/p-IgGen.git"}
    except Exception as e:
        return {"success": False, "error": str(e)}
