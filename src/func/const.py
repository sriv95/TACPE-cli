import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

CONFIG_DIR = Path(os.environ.get("TACPE_CONFIG_DIR", Path.home() / ".tacpe"))

BASE_URL = os.environ.get("TACPE_BASE_URL", "https://ta.cpe.eng.cmu.ac.th")
TEST_URL = f"{BASE_URL}/api/user/getWithSession"
REG_TIME_URL = f"{BASE_URL}/api/regTime/list"
TA_LIST_URL = f"{BASE_URL}/api/ta/listByCmuAccount"
WORK_REPORT_URL = f"{BASE_URL}/api/workReport/get"
ADD_WORK_URL = f"{BASE_URL}/api/workReport/addWork"
EDIT_WORK_URL = f"{BASE_URL}/api/workReport/editWork"
DELETE_WORK_URL = f"{BASE_URL}/api/workReport/deleteWork"
MOVE_WORK_URL = f"{BASE_URL}/api/workReport/moveWork"

# CMU registration site (class timetable import)
REG_URL = os.environ.get("TACPE_REG_URL", "https://www1.reg.cmu.ac.th")
REG_CALENDAR_PATH = "/registrationoffice/student/calendar_exam/"
REG_CALENDAR_URL = f"{REG_URL}{REG_CALENDAR_PATH}"
# Student login entry ("Login with CMU Account"); it opens the CMU sign-in page.
REG_LOGIN_URL = f"{REG_URL}/reg-authen/authen.php?login={REG_URL}/registrationoffice/student/process.php"
