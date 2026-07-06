#!/bin/bash
#SBATCH --job-name=abagent
#SBATCH --time=04:00:00
#SBATCH --output=/scratch/fast/ziv/logs/abagent_%j.out
#SBATCH --error=/scratch/fast/ziv/logs/abagent_%j.err
#SBATCH --mem-per-cpu=16G
#SBATCH --gres=gpu:Quadro_RTX_6000:4
# SBATCH --gres=gpu:Ampere_A100_80GB:1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --clusters=swan
#SBATCH --partition=standard-opig-gpu

# ── Configuration ──────────────────────────────────────────────
# No API key needed — uses your Claude Max login from ~/.claude/

# The prompt to run — override via: sbatch --export=PROMPT="your prompt" run_abagent.sh
PROMPT="${PROMPT:-Describe the antibody in /project/data/example.fasta}"

# Output directory for this job
WORK_DIR="/scratch/fast/ziv/ABagent/outputs/slurm_jobs/${SLURM_JOB_ID}"
mkdir -p "$WORK_DIR"

# Make sure log dir exists
mkdir -p /scratch/fast/ziv/logs

# ── Run Claude Code in Apptainer ──────────────────────────────
export APPTAINERENV_PROMPT="$PROMPT"

apptainer exec --nv \
    --bind /scratch/fast/ziv/ABagent:/project \
    --bind /scratch/fast/ziv/ABagent/venv:/venv:ro \
    --bind "$WORK_DIR":/workspace \
    --bind /ceph/opig-shared:/ceph/opig-shared:ro \
    --bind "$HOME/.claude":"$HOME/.claude" \
    --bind /usr/bin/apptainer:/usr/bin/apptainer:ro \
    --bind /usr/bin/singularity:/usr/bin/singularity:ro \
    --bind /usr/libexec/apptainer:/usr/libexec/apptainer:ro \
    --bind /usr/lib64/libsubid.so.5.0.0:/opt/host-libs/libsubid.so.5.0.0:ro \
    --bind /usr/lib64/libsubid.so.5:/opt/host-libs/libsubid.so.5:ro \
    --bind /usr/lib64/libeconf.so.0.7.6:/opt/host-libs/libeconf.so.0.7.6:ro \
    --bind /usr/lib64/libeconf.so.0:/opt/host-libs/libeconf.so.0:ro \
    --bind /usr/lib64/libcrypt.so.2.0.0:/opt/host-libs/libcrypt.so.2.0.0:ro \
    --bind /usr/lib64/libcrypt.so.2:/opt/host-libs/libcrypt.so.2:ro \
    --bind /etc/apptainer:/etc/apptainer:ro \
    /scratch/fast/ziv/ABagent/abagent.sif \
    bash -c 'cd /project && claude -p "$PROMPT" --dangerously-skip-permissions --verbose --output-format stream-json 2>&1 | tee /workspace/stream.log'

echo "Done. Results in: $WORK_DIR"
