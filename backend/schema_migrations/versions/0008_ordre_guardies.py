"""Les taules de l'«Ordre de guàrdies» (exportació de la pantalla de Substitucions).

Dues taules noves, buides: els valors per defecte de la tria d'activitats
(amb l'abreviatura) i de professors, que desa un admin. La resta de la BD no
canvia; a l'auth.db no hi ha res.

Només amb la còpia i la transacció de scripts.migra_esquemes (o en crear una
BD nova). Idempotent: si la BD ja té la forma nova, no fa res.
"""

from alembic import context, op

from schema_migrations.schema import (
    ordre_guardies_signature,
    ordre_guardies_statements,
    schema_signature,
    validate_ordre_guardies,
    validate_sense_motiu,
)

revision = "0008_ordre_guardies"
down_revision = "0007_fora_logo_path"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    kind = context.config.attributes["kind"]
    if schema_signature(connection) == ordre_guardies_signature(kind):
        return
    # Només des de l'esquema exacte de la 0007.
    validate_sense_motiu(connection, kind)
    for statement in ordre_guardies_statements(kind):
        connection.exec_driver_sql(statement)
    validate_ordre_guardies(connection, kind)


def downgrade():
    raise RuntimeError("Restaureu la còpia prèvia per recuperar l'esquema anterior a la 0008.")
