"""Paragraph — EGNN-based paratope (binding residue) prediction from structure."""

import os
import uuid
from pathlib import Path


def execute_run_paragraph(pdb_file: str, heavy_chain: str = "H", light_chain: str = "L") -> dict:
    """Predict paratope (binding residues) from antibody structure using Paragraph."""
    try:
        import torch
        import pandas as pd
        from Paragraph.predict import get_dataloader, evaluate_model, EGNN_Model

        if not os.path.exists(pdb_file):
            return {"success": False, "error": f"PDB file not found: {pdb_file}"}

        from datetime import datetime
        output_dir = f"paragraph_output_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        Path(output_dir).mkdir(exist_ok=True, parents=True)

        # Create pdb_H_L_csv mapping file (no header, columns: pdb_code, H_chain, L_chain)
        # Paragraph constructs path as: os.path.join(pdb_folder, pdb_code + ".pdb")
        pdb_abs = os.path.abspath(pdb_file)
        pdb_folder = os.path.dirname(pdb_abs)
        pdb_code = os.path.basename(pdb_abs).replace('.pdb', '')
        csv_path = os.path.join(output_dir, "pdb_H_L_key.csv")

        with open(csv_path, 'w') as f:
            f.write(f"{pdb_code},{heavy_chain},{light_chain}\n")

        # Load model
        device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        import Paragraph as _paragraph_pkg
        pkg_dir = os.path.dirname(_paragraph_pkg.__file__)

        # Determine model path based on chains
        if light_chain:
            model_path = os.path.join(pkg_dir, 'trained_model', 'pretrained_weights.pt')
        else:
            model_path = os.path.join(pkg_dir, 'trained_model', 'pretrained_weights_heavy.pt')

        if not os.path.exists(model_path):
            return {"success": False, "error": f"Paragraph model weights not found at {model_path}"}

        # Architecture: 22 features (20 AA one-hot + 2 chain ID one-hot)
        num_feats = 22
        model = EGNN_Model(
            num_feats=num_feats,
            graph_hidden_layer_output_dims=[num_feats] * 6,
            linear_hidden_layer_output_dims=[10] * 2
        )
        try:
            model.load_state_dict(torch.load(model_path, map_location=device))
        except RuntimeError:
            model.load_state_dict(torch.load(model_path, map_location=device))
        model.to(device)
        model.eval()

        # Get dataloader and predict
        dataloader = get_dataloader(csv_path, pdb_folder, batch_size=1)
        results = evaluate_model(model, dataloader, device)

        # Parse results — returns a DataFrame
        paratope_residues = []
        binding_residues = []
        threshold = 0.734

        if isinstance(results, pd.DataFrame):
            for _, row in results.iterrows():
                entry = {
                    "chain_type": str(row.get("chain_type", "")),
                    "chain_id": str(row.get("chain_id", "")),
                    "imgt_position": str(row.get("IMGT", "")),
                    "amino_acid": str(row.get("AA", "")),
                    "probability": float(row.get("pred", 0.0))
                }
                paratope_residues.append(entry)
                if entry["probability"] >= threshold:
                    binding_residues.append(entry)

        # Save full results
        output_file = os.path.join(output_dir, "paratope_predictions.csv")
        if isinstance(results, pd.DataFrame):
            results.to_csv(output_file, index=False)

        return {
            "success": True,
            "pdb_file": os.path.abspath(pdb_file),
            "total_residues": len(paratope_residues),
            "binding_residues_count": len(binding_residues),
            "threshold": threshold,
            "binding_residues": binding_residues,
            "all_residues": paratope_residues,
            "output_file": os.path.abspath(output_file)
        }

    except ImportError:
        return {"success": False, "error": "Paragraph not installed. Install with: pip install git+https://github.com/oxpig/Paragraph.git"}
    except Exception as e:
        return {"success": False, "error": str(e)}
