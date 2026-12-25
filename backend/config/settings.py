"""Els centres del servidor: cada un és una carpeta amb gestor.db dins de
DATA_DIR (per defecte, data/ al costat del codi). Un centre desactivat té la
marca .inactive a la seva carpeta. El camí de cada carpeta, només per
database.get_data_dir_for_institucio, que en valida el nom."""

from database import DATA_BASE_DIR, get_data_dir_for_institucio


def institucio_existeix(institucio: str) -> bool:
    """Com get_institucions_disponibles: una carpeta amb gestor.db (un nom no
    vàlid no és cap centre)."""
    try:
        return (get_data_dir_for_institucio(institucio) / "gestor.db").is_file()
    except ValueError:
        return False


def is_institucio_activa(institucio: str) -> bool:
    """Sense la marca .inactive. Un nom no vàlid no és cap centre: no s'hi entra."""
    try:
        return not (get_data_dir_for_institucio(institucio) / ".inactive").exists()
    except ValueError:
        return False


def set_institucio_activa(institucio: str, active: bool) -> None:
    """ValueError amb un nom no vàlid."""
    marca = get_data_dir_for_institucio(institucio) / ".inactive"
    if active:
        marca.unlink(missing_ok=True)
    else:
        marca.parent.mkdir(parents=True, exist_ok=True)
        marca.touch(exist_ok=True)


def get_institucions_disponibles(include_inactive: bool = False) -> list[str]:
    """Els centres de DATA_DIR (ordenats); sense `include_inactive`, només els actius."""
    if not DATA_BASE_DIR.exists():
        return []
    return sorted(
        item.name
        for item in DATA_BASE_DIR.iterdir()
        if institucio_existeix(item.name) and (include_inactive or is_institucio_activa(item.name))
    )
