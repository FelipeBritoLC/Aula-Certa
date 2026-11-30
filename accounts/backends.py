from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailOuUsuarioBackend(ModelBackend):
    """
    US-30315 / CA-LOGIN-01: o professor entra com o e-mail ou com o nome de
    usuário. O e-mail é comparado sem diferenciar maiúsculas.

    Herda do ModelBackend, então permissões e a checagem de usuário ativo
    continuam as do Django.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            username = kwargs.get(get_user_model().USERNAME_FIELD)
        if not username or password is None:
            return None

        usuario = self._encontrar(username.strip())
        if usuario is None:
            # Mesmo custo de uma senha errada, para não revelar quem tem conta.
            get_user_model()().set_password(password)
            return None
        if usuario.check_password(password) and self.user_can_authenticate(usuario):
            return usuario
        return None

    @staticmethod
    def _encontrar(identificador):
        User = get_user_model()
        usuario = User.objects.filter(username=identificador).first()
        if usuario is not None:
            return usuario
        if "@" in identificador:
            candidatos = list(User.objects.filter(email__iexact=identificador)[:2])
            if len(candidatos) == 1:
                return candidatos[0]
        return None
