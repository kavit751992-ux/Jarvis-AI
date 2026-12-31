# pip install pyttsx3==2.91 SpeechRecognition pyaudio wikipedia psutil pywhatkit pyautogui pyperclip
import datetime
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import webbrowser

import psutil
import pyautogui
import pyperclip
import pyttsx3
import pywhatkit
import speech_recognition as sr
import wikipedia

recognizer = sr.Recognizer()
ask_number = input  # the window replaces this
MEMORY_FILE = os.path.join(os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__)), "memory.json")


def load_memory():
    data = {"name": "sir", "facts": [], "links": {}, "contacts": {}}
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, encoding="utf-8") as f:
            data.update(json.load(f))
    return data


def save_memory():
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memory, f, indent=2, ensure_ascii=False)


memory = load_memory()


def ask_ai(question):
    """Returns Gemini's answer, or None if there is no key or it fails."""
    folder = os.path.dirname(MEMORY_FILE)
    for place in (folder, os.path.dirname(folder)):
        path = os.path.join(place, "gemini_key.txt")
        if os.path.exists(path):
            break
    else:
        return None
    try:
        with open(path, encoding="utf-8-sig") as f:
            key = f.read().strip()
        body = {"contents": [{"parts": [{"text":
                "Reply briefly, in plain text, in English if asked in English. If asked in Hindi or Hinglish, reply in Hinglish using Roman letters only. Question: " + question}]}]}
        request = urllib.request.Request(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": key})
        with urllib.request.urlopen(request, timeout=30) as reply:
            parts = json.load(reply)["candidates"][0]["content"]["parts"]
        return " ".join(p.get("text", "") for p in parts).replace("*", "")
    except Exception as error:
        print("AI error:", error)
        return None


def open_app(name):
    pyautogui.press("win")
    time.sleep(1)
    pyautogui.write(name, interval=0.05)
    time.sleep(1.5)
    pyautogui.press("enter")


def memory_and_apps(command):
    """Returns True if the command was handled here."""
    if command.startswith("my name is "):
        memory["name"] = command[11:].title()
        save_memory()
        speak("Nice to meet you, " + memory["name"])
    elif "what is my name" in command:
        speak("Your name is " + memory["name"])
    elif command.startswith("remember "):
        memory["facts"].append(command[9:])
        save_memory()
        speak("I will remember that.")
    elif "what do you remember" in command:
        speak(". ".join(memory["facts"]) or "Nothing yet.")
    elif "forget everything" in command:
        memory["facts"] = []
        save_memory()
        speak("Done. I have cleared the notes.")
    elif command.startswith("save link "):
        link = pyperclip.paste().strip()
        if link.startswith("http"):
            memory["links"][command[10:]] = link
            save_memory()
            speak("Link saved.")
        else:
            speak("Please copy a link first.")
    elif command.startswith("open link "):
        link = memory["links"].get(command[10:])
        if link:
            webbrowser.open(link)
        else:
            speak("I do not have that link.")
    elif command.startswith("add contact "):
        name = command[12:]
        number = ask_number(f"Type {name}'s number with country code (91...): ")
        memory["contacts"][name] = "".join(c for c in number if c.isdigit())
        save_memory()
        speak("Contact saved.")
    elif command.startswith("message "):
        name = command[8:]
        number = memory["contacts"].get(name)
        if not number:
            speak("First say, add contact " + name)
            return True
        speak("What should I write?")
        text = listen()
        if text:
            os.startfile(f"whatsapp://send?phone={number}&text={urllib.parse.quote(text)}")
            speak("Check the message and press enter to send.")
    elif "open whatsapp" in command:
        os.startfile("whatsapp:")
    elif command.startswith("play ") and "spotify" in command:
        song = command[5:].replace("on spotify", "").replace("spotify", "").strip()
        os.startfile("spotify:search:" + urllib.parse.quote(song))
        speak("Here it is on Spotify.")
    elif command in ("pause", "resume"):
        pyautogui.press("playpause")
    elif command in ("next", "next song"):
        pyautogui.press("nexttrack")
    elif "new tab" in command:
        pyautogui.hotkey("ctrl", "t")
    elif "close tab" in command:
        pyautogui.hotkey("ctrl", "w")
    elif command.startswith("start "):
        speak("Starting " + command[6:])
        open_app(command[6:])
    else:
        return False
    return True


def speak(text):
    print("JARVIS:", text)
    engine = pyttsx3.init()
    # British or male voice, if Windows has one
    voices = engine.getProperty("voices")
    for name in ("george", "david"):
        match = [v for v in voices if name in v.name.lower()]
        if match:
            engine.setProperty("voice", match[0].id)
            break
    engine.setProperty("rate", 170)
    engine.say(text)
    engine.runAndWait()


def listen():
    with sr.Microphone() as mic:
        recognizer.adjust_for_ambient_noise(mic, duration=0.5)
        print("Listening...")
        try:
            audio = recognizer.listen(mic, timeout=5, phrase_time_limit=8)
            return recognizer.recognize_google(audio, language="en-IN").lower()
        except (sr.WaitTimeoutError, sr.UnknownValueError):
            return ""
        except sr.RequestError:
            print("Internet problem")
            return ""


def status():
    battery = psutil.sensors_battery()
    power = f"Power at {int(battery.percent)} percent. " if battery else ""
    speak(f"{power}Processor at {int(psutil.cpu_percent(1))} percent. "
          f"Memory at {int(psutil.virtual_memory().percent)} percent.")


def greet():
    hour = datetime.datetime.now().hour
    part = "morning" if hour < 12 else "afternoon" if hour < 17 else "evening"
    speak(f"Good {part}, {memory['name']}. All systems are online.")
    status()


def run(command):
    if memory_and_apps(command):
        return
    if command in ("status", "battery"):
        status()
    elif "time" in command and len(command.split()) <= 5:
        speak("It is " + datetime.datetime.now().strftime("%I:%M %p") + ", sir.")
    elif command.startswith("play "):
        speak("Right away, sir.")
        pywhatkit.playonyt(command[5:])
    elif command.startswith("open "):
        site = command[5:].replace(" ", "")
        speak("Opening, sir.")
        webbrowser.open("https://" + (site if "." in site else site + ".com"))
    else:
        answer = ask_ai(command)
        if not answer and command.startswith(("who ", "what ")):
            try:
                answer = wikipedia.summary(command.split(" ", 2)[-1], sentences=2, auto_suggest=False)
            except Exception:
                pass
        speak(answer or "No answer. Please check the internet and the Gemini key.")


def handle(heard):
    """Runs one sentence. Returns False when Jarvis should stop."""
    if "jarvis" not in heard:
        return True
    print("You:", heard)
    command = heard.split("jarvis", 1)[1].strip()
    if not command:
        speak("Yes, sir?")
        command = listen()
    if not command:
        return True
    if "goodbye" in command or "shut down" in command:
        speak("Goodbye, sir.")
        return False
    try:
        run(command)
    except Exception as error:
        print("Error:", error)
        speak("I could not do that, sir.")
    return True


if __name__ == "__main__":
    greet()
    while handle(listen()):
        pass
