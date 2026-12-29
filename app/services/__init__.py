"""Business logic. The UI talks to `Cafe`; only services talk to the database."""
from datetime import datetime

from app.data.database import Database
from app.services.accounts import Accounts
from app.services.booking import Booking
from app.services.crowd import Crowd
from app.services.menu import Menu


class Cafe:
    def __init__(self, path=None, clock=datetime.now):
        self.clock = clock
        self.db = Database(path)
        self.accounts = Accounts(self.db, clock)
        self.booking = Booking(self.db, clock)
        self.crowd = Crowd(self.db, self.booking, clock)
        self.menu = Menu(self.db, clock)
