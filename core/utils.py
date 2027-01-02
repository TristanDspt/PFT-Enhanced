# core/utils.py

import logging
import sys
from pathlib import Path

import yaml

# --------------------------------------------------------------------------------

def load_yaml(filepath: Path, required: bool = False) -> dict:
    """
    Charge et retourne le contenu d'un fichier YAML.

    Args:
        filepath: Chemin du fichier YAML.
        required: Si True, un fichier absent ou vide lève une erreur.
            Si False (défaut), un fichier absent ou vide donne un
            dictionnaire vide.

    Returns:
        Dictionnaire contenant les données du fichier.

    Raises:
        FileNotFoundError: Si le fichier est absent et que required est True.
        ValueError: Si le fichier est vide et que required est True.
    """
    if not filepath.exists():
        if required:
            raise FileNotFoundError(
                f"Fichier introuvable : {filepath} "
                "(copier le fichier .example correspondant et le renseigner)"
            )
        return {}
    with open(filepath, encoding="utf-8") as f:
        data = yaml.safe_load(f)
        if data is None:
            if required:
                raise ValueError(f"Fichier YAML vide : {filepath}")
            return {}
        return data


def setup_logging(log_file: Path) -> None:
    """
    Configure le journal d'un script : fichier de log et sortie standard.

    Args:
        log_file (Path): Chemin du fichier de log.

    Returns:
        None: La configuration s'applique au logger racine.
    """
    log_file.parent.mkdir(parents=True, exist_ok=True)
    # Écran : le message seul, sans les lignes réservées au fichier
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(logging.Formatter("%(message)s"))
    console_handler.addFilter(lambda record: not getattr(record, "file_only", False))

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[logging.FileHandler(log_file, encoding="utf-8"), console_handler],
    )