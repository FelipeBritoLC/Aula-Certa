#!/usr/bin/env bash
# Script de build executado pelo Render a cada deploy.
# Configurar no painel do Render em: Settings > Build Command
#   bash build.sh
set -o errexit

pip install -r requirements.txt

python manage.py collectstatic --no-input
python manage.py migrate

# CA-MEN-04: atualiza o status das mensalidades vencidas a cada deploy.
python manage.py marcar_mensalidades_vencidas

# Cria o professor/superusuário automaticamente a partir de variáveis
# de ambiente, já que o plano gratuito do Render não dá acesso a Shell
# interativo para rodar "createsuperuser" manualmente. Não faz nada se
# as variáveis DJANGO_SUPERUSER_USERNAME/PASSWORD não estiverem
# definidas, e não sobrescreve a senha se o usuário já existir.
python manage.py create_default_superuser

# Cenário de demonstração (opcional): só roda se AULACERTA_SEED_PASSWORD
# estiver definida no Render. A cada deploy a conta de demonstração volta ao
# estado inicial, com datas relativas ao dia; as outras contas não mudam.
if [ -n "${AULACERTA_SEED_PASSWORD:-}" ]; then
  python manage.py seed_demo --recriar || echo "seed_demo falhou; o deploy continua sem o cenário de demonstração."
fi
