"""Wrapper for Humatch that configures TF memory before running."""
import os, sys
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
os.environ['TF_CUDNN_USE_AUTOTUNE'] = '0'
os.environ['TF_GPU_ALLOCATOR'] = 'cuda_malloc_async'

import tensorflow as tf
tf.config.experimental.enable_op_determinism()
gpus = tf.config.list_physical_devices('GPU')
for g in gpus:
    tf.config.experimental.set_memory_growth(g, True)

# Dispatch to Humatch CLI
mode = sys.argv[1]  # 'classify' or 'humanise'
sys.argv = sys.argv[1:]  # Remove wrapper arg
sys.argv[0] = f'Humatch-{mode}'

if mode == 'classify':
    from Humatch.classify import command_line_interface
elif mode == 'humanise':
    from Humatch.humanise import command_line_interface
else:
    raise ValueError(f"Unknown mode: {mode}")

command_line_interface()
