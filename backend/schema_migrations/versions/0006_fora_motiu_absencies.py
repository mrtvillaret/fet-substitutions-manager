"""Fora el motiu de les absències cobertes (professors_baixa.motiu).

Era un text lliure opcional («permís, formació…») on es podien acabar
escrivint motius de salut. Cap regla no el feia servir: per minimització de
dades (RGPD), l'aplicació deixa de demanar-lo i la columna s'esborra amb el
que hi hagués. La resta de la taula (i de la BD) no canvia.

Només amb la còpia i la transacció de scripts.migra_esquemes (o en crear una
BD nova). Idempotent: si la BD ja té la forma nova, no fa res.
"""

from alembic import context, op

from schema_migrations.schema import (
    schema_signature,
    sense_motiu_signature,
    validate_legacy,
    validate_sense_motiu,
)

revision = "0006_fora_motiu_absencies"
down_revision = "0005_fora_taules_legacy"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    kind = context.config.attributes["kind"]
    if schema_signature(connection) == sense_motiu_signature(kind):
        return
    # Només des de l’esquema exacte de la 0005.
    validate_legacy(connection, kind)
    if kind == "data":
        # SQLite >= 3.35: treu la columna (no té cap índex) i deixa la resta tal com era
        connection.exec_driver_sql("ALTER TABLE professors_baixa DROP COLUMN motiu")
    validate_sense_motiu(connection, kind)


def downgrade():
    raise RuntimeError("Restaureu la còpia prèvia per recuperar l’esquema anterior a la 0006.")
