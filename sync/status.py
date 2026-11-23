# Глобальный объект статуса синхронизации
sync_status = {
    "running": False,
    "current_post": 0,
    "total_posts": 0,
    "status_text": "Ожидание запуска"
}


def reset_status():
    sync_status["running"] = False
    sync_status["current_post"] = 0
    sync_status["total_posts"] = 0
    sync_status["status_text"] = "Ожидание запуска"


def update_status(text, current=0, total=0, running=True):
    sync_status["running"] = running
    sync_status["status_text"] = text
    sync_status["current_post"] = current
    sync_status["total_posts"] = total


def get_status():
    return sync_status.copy()