source ~/.pyenv/activate
pyenv activate hh_hh
cd admin
PYTHONPATH=".." celery -A admin_site worker -l info