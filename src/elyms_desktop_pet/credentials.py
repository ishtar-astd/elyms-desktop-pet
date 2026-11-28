import json
import sys


SERVICE = 'ElymsDesktopPet/API Keys'
ACCOUNT = 'api-keys'


class CredentialStoreError(Exception):
    pass


class WindowsCredentials:
    NOT_FOUND = 1168

    def __init__(self):
        from win32ctypes.pywin32 import pywintypes, win32cred

        self.api = win32cred
        self.error = pywintypes.error

    def get_password(self, service, account):
        try:
            credential = self.api.CredRead(service, self.api.CRED_TYPE_GENERIC)
        except self.error as exc:
            if exc.winerror == self.NOT_FOUND:
                return None
            raise
        if credential['UserName'] == account:
            return credential['CredentialBlob'].decode('utf-16-le')
        return None

    def set_password(self, service, account, value):
        self.api.CredWrite({
            'Type': self.api.CRED_TYPE_GENERIC,
            'TargetName': service,
            'UserName': account,
            'CredentialBlob': value,
            'Persist': self.api.CRED_PERSIST_LOCAL_MACHINE,
        }, 0)

    def delete_password(self, service, account):
        try:
            self.api.CredDelete(service, self.api.CRED_TYPE_GENERIC)
        except self.error as exc:
            if exc.winerror != self.NOT_FOUND:
                raise


def native_keyring():
    if sys.platform == 'win32':
        return WindowsCredentials()
    if sys.platform == 'darwin':
        from keyring.backends.macOS import Keyring

        return Keyring()
    raise CredentialStoreError('此系统没有可用的凭据存储。')


def load_api_keys():
    try:
        password = native_keyring().get_password(SERVICE, ACCOUNT)
        records = json.loads(password) if password is not None else {}
        if not isinstance(records, dict) or any(
            not isinstance(record, dict)
            or not isinstance(record.get('endpoint'), str)
            or not isinstance(record.get('key'), str)
            for record in records.values()
        ):
            raise ValueError('Invalid credential record')
        return records
    except Exception:
        raise CredentialStoreError('无法读取系统凭据中的 API Key。') from None


def save_api_keys(records):
    try:
        store = native_keyring()
        if records:
            store.set_password(SERVICE, ACCOUNT, json.dumps(records, separators=(',', ':')))
        elif store.get_password(SERVICE, ACCOUNT) is not None:
            store.delete_password(SERVICE, ACCOUNT)
    except Exception:
        raise CredentialStoreError('无法更新系统凭据中的 API Key，请检查系统凭据存储。') from None
