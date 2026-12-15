"""Webhook d'ops (WF 3) : reçoit les notifications d'Icinga et les reporte dans OpenProject.

Une seule route, POST /alerts/icinga, appelée par la commande de notification
d'Icinga (demo/icinga/notify-ops.sh) :
  - PROBLEM  → tâche de panne assignée à l'admin sys (une seule par panne) ;
  - RECOVERY → commentaire de retour à la normale sur cette tâche.
Les autres types de notification sont ignorés.

Lancement (service compose ops-webhook) :
    uvicorn ops.webhook:app --host 0.0.0.0 --port 8000
"""

import secrets
from urllib.parse import parse_qs

import httpx
from fastapi import FastAPI, HTTPException, Request

from ops.actions.alert import IcingaAlert
from ops.actions.errors import ActionError
from ops.actions.write.comment_alert_recovery import comment_alert_recovery
from ops.actions.write.open_alert_task import open_alert_task
from ops.config import load_settings

app = FastAPI(title="ops webhook", docs_url=None, redoc_url=None, openapi_url=None)


def is_authorized(authorization_header: str) -> bool:
    """Vérifie le jeton « Bearer » partagé avec Icinga.

    Un webhook sans jeton configuré refuse tout : il ne doit jamais tourner
    ouvert par oubli. Comparaison à temps constant (secrets.compare_digest)
    pour ne rien laisser deviner du jeton.
    """
    expected_token = load_settings().ops_webhook_token.get_secret_value()
    if not expected_token:
        return False
    return secrets.compare_digest(authorization_header, f"Bearer {expected_token}")


def parse_form_fields(body: bytes) -> dict[str, str]:
    """Décode un corps « application/x-www-form-urlencoded » en {champ : valeur}.

    Fait à la main (parse_qs) pour éviter une dépendance de plus
    (python-multipart) pour un seul formulaire.
    """
    return {name: values[0] for name, values in parse_qs(body.decode(), keep_blank_values=True).items()}


@app.post("/alerts/icinga")
async def receive_icinga_alert(request: Request) -> dict[str, str]:
    """Traite une notification d'Icinga et renvoie le compte rendu d'ops.

    Volontairement en `async` avec des actions bloquantes : les notifications
    sont traitées une par une, ce qui évite que deux notifications simultanées
    de la même panne créent deux tâches (lecture puis écriture du fichier
    d'état sans concurrence). Le volume d'alertes du POC le permet.

    Codes de retour : 401 jeton refusé, 422 notification incomplète ou
    projet / assigné introuvable, 502 outil injoignable.
    """
    if not is_authorized(request.headers.get("authorization", "")):
        raise HTTPException(status_code=401, detail="Jeton du webhook absent ou invalide.")

    fields = parse_form_fields(await request.body())
    notification_type = fields.get("notification_type", "")
    try:
        alert = IcingaAlert(
            host=fields["host"],
            service=fields.get("service", ""),
            state=fields["state"],
            output=fields.get("output", ""),
            project_identifier=fields["project"],
        )
    except KeyError as missing_field:
        raise HTTPException(status_code=422, detail=f"Champ manquant : {missing_field}")

    try:
        if notification_type == "PROBLEM":
            report = open_alert_task(alert)
        elif notification_type == "RECOVERY":
            report = comment_alert_recovery(alert)
        else:
            report = f"Notification « {notification_type} » de « {alert.state_key} » ignorée."
    except ActionError as error:
        print(f"Erreur : {error}", flush=True)
        raise HTTPException(status_code=422, detail=str(error))
    except httpx.HTTPError as error:
        # httpx n'affiche que l'URL et le code HTTP : aucun secret dans ce message.
        print(f"Échec d'un appel API : {error}", flush=True)
        raise HTTPException(status_code=502, detail=f"Échec d'un appel API : {error}")

    # Sortie standard du conteneur : visible avec « docker compose logs ops-webhook ».
    print(report, flush=True)
    return {"message": report}
