# GestureShare — Touchless Human-Computer Interaction

## Project Overview

GestureShare is a computer vision-based Touchless Human-Computer Interaction (HCI) system that enables users to interact with computers through hand gestures without physically using a mouse or keyboard.

The system uses real-time hand tracking, gesture recognition, desktop automation, presentation control, and a Django-based live analytics dashboard to provide an intuitive touchless interaction experience.

## Key Features

- Real-time hand detection and gesture recognition.
- Touchless desktop interaction.
- Gesture-based PowerPoint presentation control.
- Volume and brightness control.
- Automatic gesture activity logging.
- Live analytics dashboard.
- Gesture confirmation and cooldown mechanisms.
- On-screen gesture feedback.
- Adaptive camera autozoom in presentation mode.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application logic |
| OpenCV | Real-time camera processing |
| MediaPipe | Hand landmark detection |
| CVZone | Hand tracking and gesture processing |
| PyAutoGUI | Computer automation |
| PyGetWindow | Active window detection |
| Django | Web application and backend |
| Pandas | Gesture data analysis |
| Chart.js | Interactive data visualization |
| HTML, CSS, JavaScript | Dashboard interface |
| CSV | Gesture activity storage |

## System Workflow

1. The webcam captures the user's hand movements.
2. OpenCV processes the video frames.
3. MediaPipe detects hand landmarks.
4. The gesture recognition module identifies predefined hand gestures.
5. Recognized gestures are mapped to computer actions.
6. The system executes the corresponding action.
7. Gesture activity is recorded in `gesture_log.csv`.
8. Django processes the recorded data and serves analytics through an API.
9. The dashboard automatically updates every two seconds.

## Presentation Gesture Controls

| Gesture | Action |
|---|---|
| Open palm | Next slide |
| Closed fist | Previous slide |
| Thumbs up | First slide |
| Thumbs down | Last slide |
| Victory gesture | Start slideshow |
| Victory gesture again after release | Exit slideshow |

## Installation and Setup

### Prerequisites

- Python 3.11 recommended
- Working webcam
- Microsoft PowerPoint for presentation mode on Windows
- Modern web browser

### Step 1: Open the project directory

```cmd
cd gesture_dashboard_django
```

### Step 2: Create a virtual environment

```cmd
python -m venv .venv
```

### Step 3: Activate the virtual environment

Windows CMD:

```cmd
.venv\Scripts\activate.bat
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Step 4: Install dependencies

```cmd
pip install -r requirements.txt
```

## Running the Application

### Mode 1: Desktop Gesture Control

```cmd
python gesture_control.py
```

### Mode 2: Presentation Gesture Control

```cmd
python presentation.py
```

Open Microsoft PowerPoint and keep the presentation window active while performing gestures.

To enable the camera preview for debugging:

```cmd
python presentation.py --debug
```

Run only one gesture controller at a time to avoid webcam access conflicts.

### Start the Live Analytics Dashboard

Open a separate terminal, activate the virtual environment, and run:

```cmd
python manage.py runserver
```

Open the dashboard in your browser:

http://127.0.0.1:8000/

## Live Analytics Dashboard

The dashboard provides:

- Total recorded gesture events.
- Most frequently used gesture.
- Action distribution.
- Desktop versus presentation activity.
- Gesture usage over time.
- Volume and brightness trends.
- Raw gesture activity logs.

The dashboard fetches updated analytics from `/api/data/` every two seconds without requiring a manual page refresh.

## Gesture Log Configuration

By default, the Django dashboard reads `gesture_log.csv` from the directory containing `manage.py`.

Launch the gesture controller from the same directory to keep both components connected to the same log file.

Alternatively, configure a custom log location.

Windows CMD:

```cmd
set GESTURE_LOG_PATH=C:\path\to\gesture_log.csv
```

PowerShell:

```powershell
$env:GESTURE_LOG_PATH="C:\path\to\gesture_log.csv"
```

## Project Structure

```text
gesture_dashboard_django/
├── config/
├── dashboard/
│   ├── templates/
│   │   └── dashboard/
│   │       └── index.html
│   └── views.py
├── gesture_control.py
├── presentation.py
├── gesture_logger.py
├── gesture_osd.py
├── gesture_log.csv
├── manage.py
├── requirements.txt
└── README.md
```

## Running the Complete Demo

Terminal 1 — Gesture controller:

```cmd
python gesture_control.py
```

Alternatively, for presentation mode:

```cmd
python presentation.py
```

Terminal 2 — Analytics dashboard:

```cmd
python manage.py runserver
```

Perform gestures in front of the webcam and observe the recorded activity on the live dashboard.

## Troubleshooting

- **Camera not detected:** Check webcam permissions and close other camera applications.
- **Python file not found:** Verify that the terminal is opened in the correct project directory.
- **Gestures not recognized:** Ensure adequate lighting and proper hand positioning.
- **Presentation commands not working:** Keep PowerPoint active and verify that the F5 keyboard shortcut starts the slideshow.
- **Repeated gesture actions:** Verify gesture locking, cooldown, and release detection.
- **Dashboard not updating:** Confirm that both components use the same CSV log file.

## Migration from Streamlit to Django

The previous Streamlit analytics dashboard has been replaced with a Django web application.

Django handles backend data processing and API responses, while JavaScript and Chart.js provide dynamic frontend visualization.

The existing CSV-based gesture logging mechanism is retained.

## Future Enhancements

- Custom gesture configuration.
- Improved gesture recognition accuracy.
- Verified presentation state detection.
- Database-backed gesture activity storage.
- Multi-user analytics.
- Accessibility-focused interaction modes.
- Cross-platform compatibility.

## Project Objective

The objective of GestureShare is to explore computer vision-based human-computer interaction and develop an accessible, intuitive, and touchless alternative to conventional computer input methods.