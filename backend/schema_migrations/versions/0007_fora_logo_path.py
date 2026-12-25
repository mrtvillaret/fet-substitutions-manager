"""Fora la clau logo_path de la configuració.

Era la ruta absoluta del logo, que es trencava en còpies i restauracions.
Des que el logo és sempre el `logo.*` de la carpeta del centre
(configuracio.services.cami_logo), cap codi no la llegeix ni l'escriu, però
les BD antigues encara la tenen. L'esquema no canvia: només s'esborra
aquesta fila de `configuracio`; la resta de la BD queda igual.

Només amb la còpia i la transacció de scripts.migra_esquemes (o en crear una
BD nova). Idempotent: si la fila ja no hi és, no fa res.
"""

from alembic import context, op

from schema_migrations.schema import validate_sense_motiu

revision = "0007_fora_logo_path"
down_revision = "0006_fora_motiu_absencies"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    kind = context.config.attributes["kind"]
    # Només des de l'esquema de la 0006, que aquesta revisió no canvia.
    validate_sense_motiu(connection, kind)
    if kind == "data":
        connection.exec_driver_sql("DELETE FROM configuracio WHERE clau = 'logo_path'")


def downgrade():
    # No es restaura: la clau no la llegeix cap codi (cami_logo calcula el logo).
    pass
