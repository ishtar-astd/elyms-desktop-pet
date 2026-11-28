import base64
import io
import json
import os
import shutil
import sys
import wave
from pathlib import Path

from PyQt5.QtCore import QDir, QObject, QProcess, QProcessEnvironment, QTemporaryFile, QTimer, QUrl, pyqtSignal
from PyQt5.QtNetwork import QNetworkAccessManager, QNetworkProxy, QNetworkReply, QNetworkRequest

try:
    from PyQt5.QtMultimedia import QAudio, QAudioDeviceInfo, QAudioFormat, QAudioInput, QSoundEffect
except ImportError:
    QAudioInput = None
    QSoundEffect = None

try:
    from PyQt5.QtTextToSpeech import QTextToSpeech
except ImportError:
    QTextToSpeech = None


class Recorder(QObject):
    finished = pyqtSignal(bytes)
    failed = pyqtSignal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.audio = None
        self.source = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.finish)

    @property
    def active(self):
        return self.audio is not None

    def start(self):
        if QAudioInput is None:
            return '当前 Qt 环境缺少录音组件。'
        device = QAudioDeviceInfo.defaultInputDevice()
        if device.isNull():
            return '没有找到麦克风，请检查设备和系统权限。'
        audio_format = QAudioFormat()
        audio_format.setCodec('audio/pcm')
        audio_format.setSampleRate(16000)
        audio_format.setChannelCount(1)
        audio_format.setSampleSize(16)
        audio_format.setSampleType(QAudioFormat.SignedInt)
        audio_format.setByteOrder(QAudioFormat.LittleEndian)
        if not device.isFormatSupported(audio_format):
            audio_format = device.nearestFormat(audio_format)
        if (audio_format.codec() != 'audio/pcm'
                or audio_format.sampleType() != QAudioFormat.SignedInt
                or audio_format.byteOrder() != QAudioFormat.LittleEndian
                or audio_format.sampleSize() not in (16, 24, 32)):
            return '当前麦克风未提供兼容的 PCM 录音格式。'
        self.format = audio_format
        self.buffer = bytearray()
        self.audio = QAudioInput(device, audio_format, self)
        self.source = self.audio.start()
        if self.source is None or self.audio.error() != QAudio.NoError:
            self.cancel()
            return '麦克风启动失败，请检查系统录音权限。'
        self.source.readyRead.connect(self.read_buffer)
        self.audio.stateChanged.connect(self.audio_state_changed)
        self.timer.start(30_000)
        return None

    def read_buffer(self):
        if self.source is not None:
            self.buffer.extend(bytes(self.source.readAll()))

    def audio_state_changed(self, state):
        if self.audio is not None and state == QAudio.StoppedState and self.audio.error() != QAudio.NoError:
            self.cancel()
            self.failed.emit('录音已中断，请检查麦克风和录音权限。')

    def finish(self):
        if not self.active:
            return
        self.read_buffer()
        frame_bytes = self.format.channelCount() * (self.format.sampleSize() // 8)
        length = len(self.buffer) // frame_bytes * frame_bytes
        self.cancel()
        if length < self.format.sampleRate() * frame_bytes // 4:
            self.failed.emit('录音太短了，请重试。')
            return
        output = io.BytesIO()
        with wave.open(output, 'wb') as wav:
            wav.setnchannels(self.format.channelCount())
            wav.setsampwidth(self.format.sampleSize() // 8)
            wav.setframerate(self.format.sampleRate())
            wav.writeframes(self.buffer[:length])
        self.finished.emit(output.getvalue())

    def cancel(self):
        self.timer.stop()
        if self.audio is not None:
            audio, self.audio = self.audio, None
            self.source = None
            audio.stop()
            audio.deleteLater()


WINDOWS_SPEECH = r"""
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
$text = [Console]::In.ReadToEnd()
Add-Type -AssemblyName System.Speech
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $chinese = $speaker.GetInstalledVoices() |
        Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'zh*' } |
        Sort-Object { $_.VoiceInfo.Culture.Name -ne 'zh-CN' } |
        Select-Object -First 1
    if ($null -ne $chinese) { $speaker.SelectVoice($chinese.VoiceInfo.Name) }
    $speaker.Speak($text)
} finally {
    $speaker.Dispose()
}
"""


def tts_endpoint(base):
    url = QUrl(base, QUrl.StrictMode)
    if (
        not url.isValid()
        or url.scheme() != 'http'
        or url.host() not in ('127.0.0.1', '::1')
        or url.port(-1) not in range(1, 65536)
        or url.userInfo()
        or url.path() not in ('', '/')
        or url.hasQuery()
        or url.hasFragment()
    ):
        raise ValueError('角色语音地址应为本机 HTTP 地址，如 http://127.0.0.1:9886。')
    url.setPath('/tts')
    return url


class VoiceStartup(QObject):
    finished = pyqtSignal(str)

    def __init__(self, config, base, parent):
        super().__init__(parent)
        self.config = config
        self.base = tts_endpoint(base)
        self.ready = False
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.MergedChannels)
        self.process.finished.connect(self.finish)
        self.process.errorOccurred.connect(self.process_error)
        env = QProcessEnvironment.systemEnvironment()
        env.remove('PYTHONHOME')
        env.remove('PYTHONPATH')
        env.insert('PYTHONUTF8', '1')
        self.process.setProcessEnvironment(env)

    def matches(self, base):
        try:
            return self.base == tts_endpoint(base)
        except ValueError:
            return False

    def start(self):
        if self.process.state() != QProcess.NotRunning:
            return
        files = (self.config.get('python'), self.config.get('script'))
        if not all(isinstance(file, str) and Path(file).is_absolute() and Path(file).is_file() for file in files):
            self.finished.emit('找不到角色语音启动文件，请检查 tts-local.json。')
            return
        python, script = files
        self.ready = False
        self.process.setWorkingDirectory(str(Path(script).parent))
        self.process.start(python, ['-B', script, '--start'])

    def process_error(self, error):
        if error == QProcess.FailedToStart:
            self.finished.emit('无法启动角色语音，请检查 tts-local.json 中的 Python。')

    def finish(self, exit_code, exit_status):
        self.ready = exit_status == QProcess.NormalExit and exit_code == 0
        output = bytes(self.process.readAll()).decode('utf-8', errors='replace').strip()
        message = output.splitlines()[-1] if output else '角色语音启动失败。'
        self.finished.emit('' if self.ready else message)

    def stop(self):
        if self.process.state() != QProcess.NotRunning:
            self.process.kill()
            self.process.waitForFinished(500)


class LocalVoice(QObject):
    failed = pyqtSignal(str)
    playing = pyqtSignal()
    unavailable = pyqtSignal()

    def __init__(self, parent):
        super().__init__(parent)
        self.network = QNetworkAccessManager(self)
        self.network.setProxy(QNetworkProxy(QNetworkProxy.NoProxy))
        self.reply = None
        self.effect = None
        self.audio_file = None
        self.audio_data = bytearray()

    def say(self, text, base, reference, prompt):
        endpoint = tts_endpoint(base)
        request = QNetworkRequest(endpoint)
        request.setHeader(QNetworkRequest.ContentTypeHeader, 'application/json; charset=utf-8')
        request.setAttribute(QNetworkRequest.RedirectPolicyAttribute, QNetworkRequest.ManualRedirectPolicy)
        request.setTransferTimeout(120_000)
        payload = json.dumps({
            'text': text,
            'text_lang': 'zh',
            'ref_audio_path': reference,
            'prompt_lang': 'zh',
            'prompt_text': prompt,
            'media_type': 'wav',
            'streaming_mode': False,
        }, ensure_ascii=False).encode('utf-8')
        reply = self.network.post(request, payload)
        self.reply = reply
        reply.readyRead.connect(lambda: self.read_audio(reply))
        reply.finished.connect(lambda: self.finish_request(reply))

    def read_audio(self, reply):
        if self.reply is not reply:
            return
        self.audio_data.extend(bytes(reply.readAll()))
        if len(self.audio_data) > 64 * 1024 * 1024:
            self.stop()
            self.failed.emit('合成的语音文件过大，请朗读一段较短的回复。')

    def finish_request(self, reply):
        try:
            if self.reply is not reply:
                return
            self.read_audio(reply)
            if self.reply is not reply:
                return
            self.reply = None
            status = reply.attribute(QNetworkRequest.HttpStatusCodeAttribute)
            if reply.error() != QNetworkReply.NoError or status != 200:
                if reply.error() == QNetworkReply.ConnectionRefusedError:
                    self.unavailable.emit()
                else:
                    self.failed.emit('角色语音合成失败，请检查服务、参考音频和对应台词。')
                return
            audio = bytes(self.audio_data)
            with wave.open(io.BytesIO(audio), 'rb') as wav:
                if not wav.getnframes():
                    raise ValueError('empty sound')
            self.play(audio)
        except (wave.Error, EOFError, OSError, ValueError):
            self.failed.emit('无法播放角色语音，请检查服务返回的 WAV 和系统音频输出。')
        finally:
            self.audio_data.clear()
            reply.deleteLater()

    def play(self, audio):
        audio_file = QTemporaryFile(QDir.tempPath() + '/elyms-XXXXXX.wav', self)
        if not audio_file.open() or audio_file.write(audio) != len(audio):
            audio_file.deleteLater()
            raise OSError('could not write WAV')
        audio_file.close()
        self.audio_file = audio_file
        effect = QSoundEffect(self)
        self.effect = effect
        started = False

        def load():
            if self.effect is not effect:
                return
            if effect.status() == QSoundEffect.Ready:
                effect.play()
            elif effect.status() == QSoundEffect.Error:
                self.stop()
                self.failed.emit('角色语音播放失败，请检查系统音频输出。')

        def update_playback():
            nonlocal started
            if self.effect is not effect:
                return
            if effect.isPlaying():
                started = True
                self.playing.emit()
            elif started:
                self.stop()

        effect.statusChanged.connect(load)
        effect.playingChanged.connect(update_playback)
        effect.setSource(QUrl.fromLocalFile(audio_file.fileName()))

    def stop(self):
        if self.reply is not None:
            reply, self.reply = self.reply, None
            reply.abort()
        self.audio_data.clear()
        if self.effect is not None:
            effect, self.effect = self.effect, None
            effect.stop()
            effect.setSource(QUrl())
            effect.deleteLater()
        if self.audio_file is not None:
            self.audio_file.deleteLater()
            self.audio_file = None


class Speaker(QObject):
    failed = pyqtSignal(str)
    local_playing = pyqtSignal()
    local_unavailable = pyqtSignal()

    def __init__(self, parent):
        super().__init__(parent)
        self.engine = None
        self.process = None
        self.local_voice = None
        if QTextToSpeech is not None and QTextToSpeech.availableEngines():
            self.engine = QTextToSpeech(parent)
            chinese = [locale for locale in self.engine.availableLocales() if locale.name().startswith('zh')]
            if chinese:
                self.engine.setLocale(next((locale for locale in chinese if locale.name() == 'zh_CN'), chinese[0]))

    def say(self, text, local_voice=None):
        self.stop()
        text = text[:1500]
        if local_voice is not None:
            if QSoundEffect is None:
                self.failed.emit('当前 Qt 环境缺少角色语音播放组件。')
                return True
            if self.local_voice is None:
                self.local_voice = LocalVoice(self)
                self.local_voice.failed.connect(self.failed)
                self.local_voice.playing.connect(self.local_playing)
                self.local_voice.unavailable.connect(self.local_unavailable)
            self.local_voice.say(text, *local_voice)
            return True
        if self.engine is not None and self.engine.availableVoices():
            self.engine.say(text)
            return True
        if sys.platform == 'win32':
            program = shutil.which('pwsh.exe') or os.path.join(
                os.environ.get('SystemRoot', r'C:\Windows'),
                'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe',
            )
            script = base64.b64encode(WINDOWS_SPEECH.encode('utf-16-le')).decode('ascii')
            args = ['-NoProfile', '-NonInteractive', '-WindowStyle', 'Hidden', '-EncodedCommand', script]
        elif sys.platform == 'darwin':
            program, args = '/usr/bin/say', ['-f', '-']
        else:
            return False
        process = QProcess(self)
        self.process = process

        def write_text():
            process.write(text.encode('utf-8'))
            process.closeWriteChannel()

        def complete(ok):
            if self.process is process:
                self.process = None
                if not ok:
                    self.failed.emit('系统语音播放失败，请检查已安装的语音和音频输出。')
            process.deleteLater()

        process.started.connect(write_text)
        process.finished.connect(lambda code, status: complete(code == 0 and status == QProcess.NormalExit))
        process.errorOccurred.connect(lambda error: complete(False) if error == QProcess.FailedToStart else None)
        process.start(program, args)
        return True

    def stop(self):
        if self.local_voice is not None:
            self.local_voice.stop()
        if self.engine is not None:
            self.engine.stop()
        if self.process is not None:
            process, self.process = self.process, None
            process.kill()
            process.waitForFinished(100)
