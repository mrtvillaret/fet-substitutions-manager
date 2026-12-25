"""La taula dels candidats de la quota de substitucions (quota_candidats).

Una taula nova, buida: qui podia cobrir cada data i hora quan el motor hi va
triar. La resta de la BD no canvia; a l'auth.db no hi ha res.

Només amb la còpia i la transacció de scripts.migra_esquemes (o en crear una
BD nova). Idempotent: si la BD ja té la forma nova, no fa res.
"""

from alembic import context, op

from schema_migrations.schema import (
    current_signature,
    quota_statements,
    schema_signature,
    validate_current,
    validate_ordre_guardies,
)

revision = "0009_quota_candidats"
down_revision = "0008_ordre_guardies"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    kind = context.config.attributes["kind"]
    if schema_signature(connection) == current_signature(kind):
        return
    # Només des de l'esquema exacte de la 0008.
    validate_ordre_guardies(connection, kind)
    for statement in quota_statements(kind):
        connection.exec_driver_sql(statement)
    validate_current(connection, kind)


def downgrade():
    raise RuntimeError("Restaureu la còpia prèvia per recuperar l'esquema anterior a la 0009.")
