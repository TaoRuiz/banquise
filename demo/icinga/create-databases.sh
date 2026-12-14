# Création des trois bases d'Icinga dans un seul serveur MariaDB :
#   - icingadb  : état courant et historique de la supervision (Icinga DB) ;
#   - icingaweb : utilisateurs, groupes et préférences d'Icinga Web 2 ;
#   - director  : configuration gérée par le module Director.
#
# Ce fichier est lu (« sourcé ») par l'image MariaDB au tout premier démarrage
# uniquement, d'où l'accès à la fonction docker_process_sql de l'image.
# L'utilisateur « icinga » est créé par l'image via MARIADB_USER.

docker_process_sql <<-EOSQL
	CREATE DATABASE IF NOT EXISTS icingadb CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
	CREATE DATABASE IF NOT EXISTS icingaweb CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
	CREATE DATABASE IF NOT EXISTS director CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
	GRANT ALL PRIVILEGES ON icingadb.* TO 'icinga'@'%';
	GRANT ALL PRIVILEGES ON icingaweb.* TO 'icinga'@'%';
	GRANT ALL PRIVILEGES ON director.* TO 'icinga'@'%';
EOSQL
