from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./carhelper.db"
    secret_key: str = "dev-secret-change-me"
    public_url: str = "http://localhost:8080"
    allow_registration: bool = False  # nur das erste Konto darf sich ohne Weiteres registrieren
    trusted_proxies: int = 1  # Proxys vor dem Webserver (Nginx Proxy Manager = 1), für die Login-Drosselung
    token_expire_days: int = 30
    frame_ancestors: str = ""  # Adressen, die CarHelper einbetten dürfen (z. B. Home Assistant), mit Leerzeichen getrennt
    timezone: str = "Europe/Berlin"

    # Erinnerungen per ntfy (Push aufs Handy). Das Thema stellt jeder Nutzer selbst ein.
    ntfy_server: str = "https://ntfy.sh"
    reminders_enabled: bool = True
    reminder_hour: int = 8  # Stunde (Ortszeit), zu der fällige Punkte gemeldet werden

    # OBD: Messpunkte annehmen und wie lange die Rohwerte aufbewahrt werden (Fahrten bleiben immer)
    obd_enabled: bool = True
    obd_retention_days: int = 90

    # Updates aus der App: interner Update-Dienst (leer = keiner) und Push bei neuen Versionen
    updater_url: str = ""
    update_notify: bool = True

    # Hintergrundarbeiten: Home Assistant abfragen, Paperless abholen, wiederkehrende Kosten buchen
    jobs_enabled: bool = True
    ha_poll_seconds: int = 60
    paperless_poll_minutes: int = 10

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
