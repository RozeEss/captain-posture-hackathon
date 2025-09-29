from os import system, name
from threading import Lock
from termcolor import colored
import time
import pygame

def clear_console():
    if name == 'nt':  # windows
        system('cls')
    else:  # linux
        system('clear')

class Logger:
    """
    A simpler logger class.
    """

    def __init__(self, logger_name: str):
        self.name = logger_name
        self.lock = Lock()
        pygame.mixer.init()  # Initialize pygame mixer for sound

    def notify(self, message: str, color: str = 'white', with_sound: bool = False):
        """
        Logs a message to the console after obtaining a lock.
        :param color: The color of the message.
        :param with_sound: Whether to play a sound.
        :param message: The message to log.
        """
        self.lock.acquire()
        print(colored(f'[{time.strftime("%H:%M:%S", time.localtime())}] {message}', color))
        self.lock.release()

        if with_sound:
            # Use pygame internal beep (no file required)
            try:
                sound_data = [1000] * 1000  # Simple beep waveform
                sound = pygame.sndarray.make_sound(sound_data)
                sound.play()
            except Exception as e:
                print(f"Sound error: {e}")  # Fallback if sound fails