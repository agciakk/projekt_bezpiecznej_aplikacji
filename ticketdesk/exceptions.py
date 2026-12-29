class TicketDeskError(Exception):
    """Bazowy, bezpieczny błąd aplikacji bez ujawniania szczegółów technicznych."""


class AuthenticationError(TicketDeskError):
    """Błąd uwierzytelniania lub wygasłej/zakończonej sesji."""


class AuthorizationError(TicketDeskError):
    """Brak uprawnień roli lub próba dostępu do cudzego zgłoszenia."""


class ValidationError(TicketDeskError):
    """Niepoprawne dane wejściowe."""


class BusinessRuleError(TicketDeskError):
    """Naruszenie reguły biznesowej lub niedozwolone przejście stanu."""
