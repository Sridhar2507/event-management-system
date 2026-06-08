import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

DB_PATH = Path(__file__).resolve().parent / "uvent.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def row_to_dict(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    if row is None:
        return None
    return dict(row)


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                name TEXT NOT NULL,
                department TEXT,
                contact TEXT,
                is_admin INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                event_type TEXT NOT NULL,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                venue TEXT NOT NULL,
                rules TEXT,
                prizes TEXT,
                max_participants INTEGER,
                registration_deadline TEXT,
                created_by INTEGER,
                created_at TEXT NOT NULL,
                FOREIGN KEY (created_by) REFERENCES users (id)
            );

            CREATE TABLE IF NOT EXISTS registrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                event_id INTEGER NOT NULL,
                registration_date TEXT NOT NULL,
                UNIQUE(user_id, event_id),
                FOREIGN KEY (user_id) REFERENCES users (id),
                FOREIGN KEY (event_id) REFERENCES events (id)
            );
            """
        )
        conn.commit()


# ── User operations ──────────────────────────────────────────

def create_user(email, password_hash, name, department="", contact="", is_admin=0) -> int:
    created_at = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO users (email, password_hash, name, department, contact, is_admin, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (email.lower().strip(), password_hash, name.strip(),
             department.strip(), contact.strip(), is_admin, created_at),
        )
        conn.commit()
        return cursor.lastrowid


def get_user_by_email(email) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (email.lower().strip(),)
        ).fetchone()
        return row_to_dict(row)


def get_user_by_id(user_id) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return row_to_dict(row)


# ── Event operations ─────────────────────────────────────────

def create_event(data: Dict[str, Any], created_by=None) -> int:
    created_at = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO events (
                title, description, category, event_type, date, time, venue,
                rules, prizes, max_participants, registration_deadline, created_by, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["title"].strip(), data["description"].strip(),
                data["category"].strip(), data["event_type"].strip(),
                data["date"], data["time"], data["venue"].strip(),
                (data.get("rules") or "").strip(), (data.get("prizes") or "").strip(),
                data.get("max_participants") or None,
                data.get("registration_deadline") or None,
                created_by, created_at,
            ),
        )
        conn.commit()
        return cursor.lastrowid


def update_event(event_id: int, data: Dict[str, Any]) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE events
            SET title=?, description=?, category=?, event_type=?, date=?, time=?,
                venue=?, rules=?, prizes=?, max_participants=?, registration_deadline=?
            WHERE id=?
            """,
            (
                data["title"].strip(), data["description"].strip(),
                data["category"].strip(), data["event_type"].strip(),
                data["date"], data["time"], data["venue"].strip(),
                (data.get("rules") or "").strip(), (data.get("prizes") or "").strip(),
                data.get("max_participants") or None,
                data.get("registration_deadline") or None,
                event_id,
            ),
        )
        conn.commit()


def delete_event(event_id: int) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM registrations WHERE event_id=?", (event_id,))
        conn.execute("DELETE FROM events WHERE id=?", (event_id,))
        conn.commit()


def get_event(event_id: int) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT e.*, COUNT(r.id) AS registration_count
            FROM events e
            LEFT JOIN registrations r ON e.id = r.event_id
            WHERE e.id = ?
            GROUP BY e.id
            """,
            (event_id,),
        ).fetchone()
        return row_to_dict(row)


def list_events(filters=None) -> List[Dict[str, Any]]:
    filters = filters or {}
    conditions: List[str] = []
    values: List[Any] = []

    search = filters.get("search", "").strip()
    if search:
        conditions.append("(title LIKE ? OR description LIKE ? OR venue LIKE ?)")
        like = f"%{search}%"
        values.extend([like, like, like])

    category = filters.get("category", "").strip()
    if category:
        conditions.append("category = ?")
        values.append(category)

    date_value = filters.get("date", "").strip()
    if date_value:
        conditions.append("date = ?")
        values.append(date_value)

    event_type = filters.get("event_type", "").strip()
    if event_type:
        conditions.append("event_type = ?")
        values.append(event_type)

    where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    query = f"""
        SELECT e.*, COUNT(r.id) AS registration_count
        FROM events e
        LEFT JOIN registrations r ON e.id = r.event_id
        {where_clause}
        GROUP BY e.id
        ORDER BY date ASC, time ASC
    """

    with get_connection() as conn:
        rows = conn.execute(query, values).fetchall()
        return [dict(row) for row in rows]


# ── Registration operations ─────────────────────────────────

def get_user_registrations(user_id: int) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT r.id AS registration_id, r.registration_date, e.*
            FROM registrations r
            INNER JOIN events e ON r.event_id = e.id
            WHERE r.user_id = ?
            ORDER BY e.date ASC, e.time ASC
            """,
            (user_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_event_registrations(event_id: int) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT r.id AS registration_id, r.registration_date, u.name, u.email, u.department, u.contact
            FROM registrations r
            INNER JOIN users u ON r.user_id = u.id
            WHERE r.event_id = ?
            ORDER BY r.registration_date DESC
            """,
            (event_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def user_has_registered(user_id: int, event_id: int) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id FROM registrations WHERE user_id=? AND event_id=?",
            (user_id, event_id),
        ).fetchone()
        return row is not None


def register_user_for_event(user_id: int, event_id: int) -> Dict[str, Any]:
    event = get_event(event_id)
    if not event:
        return {"success": False, "message": "Event not found."}

    if user_has_registered(user_id, event_id):
        return {"success": False, "message": "You have already registered for this event."}

    deadline = event.get("registration_deadline")
    if deadline and deadline < datetime.utcnow().date().isoformat():
        return {"success": False, "message": "Registration deadline has passed."}

    max_p = event.get("max_participants")
    reg_c = event.get("registration_count", 0)
    if max_p and reg_c >= max_p:
        return {"success": False, "message": "This event is already full."}

    with get_connection() as conn:
        conn.execute(
            "INSERT INTO registrations (user_id, event_id, registration_date) VALUES (?, ?, ?)",
            (user_id, event_id, datetime.utcnow().isoformat()),
        )
        conn.commit()

    return {"success": True, "message": "Registration completed successfully."}


# ── Seed data ────────────────────────────────────────────────

def seed_default_data(admin_password_hash: str) -> None:
    with get_connection() as conn:
        # Admin user
        admin_exists = conn.execute(
            "SELECT id FROM users WHERE email=?", ("admin@uvent.edu",)
        ).fetchone()
        if not admin_exists:
            conn.execute(
                """
                INSERT INTO users (email, password_hash, name, department, contact, is_admin, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                ("admin@uvent.edu", admin_password_hash, "U-Vent Admin",
                 "Student Affairs", "9999999999", 1, datetime.utcnow().isoformat()),
            )

        event_count = conn.execute("SELECT COUNT(*) AS count FROM events").fetchone()["count"]
        if event_count == 0:
            # (title, description, category, event_type, date, time, venue, rules, prizes, max_participants, registration_deadline)
            sample_events = [

                # ── COIMBATORE ────────────────────────────────
                (
                    "CodeSprint 2026 — PSG Tech",
                    "24-hour hackathon at PSG College of Technology focused on solving real-world campus challenges using AI and cloud technologies.",
                    "Technical", "Hackathon",
                    "2026-05-06", "09:00",
                    "Innovation Lab, PSG College of Technology, Coimbatore",
                    "Teams of 2–4. College ID mandatory. Bring your own laptops.",
                    "₹20,000 cash + internship interview opportunities.",
                    150, "2026-05-01",
                ),
                (
                    "Design Thinking Workshop — Amrita",
                    "Hands-on workshop on user research, rapid ideation, and prototype building conducted by industry mentors from Amrita Vishwa Vidyapeetham.",
                    "Technical", "Workshop",
                    "2026-05-12", "11:00",
                    "Design Studio, Amrita School of Engineering, Coimbatore",
                    "Open to all departments. Carry a notebook or laptop.",
                    "Certificate of participation for all attendees.",
                    80, "2026-05-10",
                ),
                (
                    "Coimbatore Tech Fest — KPR Institute",
                    "Annual national-level technical symposium featuring paper presentations, project expo, and coding battles across multiple tracks.",
                    "Technical", "Symposium",
                    "2026-06-14", "09:00",
                    "Main Auditorium, KPR Institute of Engineering and Technology, Coimbatore",
                    "Individual or team entries accepted. Abstracts due 3 days before event.",
                    "₹15,000 overall winner. Best paper: ₹5,000.",
                    400, "2026-06-10",
                ),
                (
                    "Robo Wars — Sri Ramakrishna Engineering College",
                    "Battle arena for autonomous and manually controlled robots. Compete in weight classes from 1 kg to 15 kg.",
                    "Technical", "Tournament",
                    "2026-05-24", "10:00",
                    "Mechanical Workshop, Sri Ramakrishna Engineering College, Coimbatore",
                    "Robots must comply with safety standards. Overseas entry allowed.",
                    "Champion: ₹10,000 + rolling trophy.",
                    60, "2026-05-20",
                ),
                (
                    "Rhythms of Kongu — Cultural Night",
                    "Inter-college cultural extravaganza celebrating folk arts, classical dance, and modern music from the Kongu Nadu region.",
                    "Non-Technical", "Cultural",
                    "2026-05-18", "18:00",
                    "Open Air Theatre, PSG College of Arts & Science, Coimbatore",
                    "Registered performers must report 2 hours early.",
                    "Trophies for best solo, duet, and group performances.",
                    300, "2026-05-14",
                ),

                # ── CHENNAI ───────────────────────────────────
                (
                    "SRM HackFest 2026",
                    "36-hour national hackathon at SRM Institute of Science and Technology with problem statements from top tech companies including fintech, health-tech, and ed-tech.",
                    "Technical", "Hackathon",
                    "2026-05-09", "08:00",
                    "Techno Hub, SRM Institute of Science & Technology, Kattankulathur, Chennai",
                    "Teams of 3–5. Pre-registration mandatory. Bring own devices.",
                    "₹50,000 total prize pool. Winner: ₹25,000.",
                    200, "2026-05-04",
                ),
                (
                    "Anna University Paper Presentation",
                    "State-level technical paper presentation competition covering Computer Science, Electronics, Mechanical, and Civil engineering domains.",
                    "Technical", "Paper Presentation",
                    "2026-06-05", "09:30",
                    "Seminar Complex, Anna University, Guindy, Chennai",
                    "Max 2 authors per paper. Submit via portal 7 days before event.",
                    "Best paper: ₹8,000. Top 3 papers get publication assistance.",
                    250, "2026-05-29",
                ),
                (
                    "Loyola Cultural Carnival",
                    "Three-day cultural mega-fest at Loyola College featuring stand-up comedy, street play competitions, debate, and music battles from 80+ colleges.",
                    "Non-Technical", "Cultural",
                    "2026-06-20", "10:00",
                    "Loyola College Grounds, Nungambakkam, Chennai",
                    "Each event has separate entry. Register for individual competitions.",
                    "Overall champion college wins ₹30,000 rolling shield.",
                    1200, "2026-06-15",
                ),
                (
                    "Chennai Web Dev Bootcamp — SRM",
                    "Intensive 2-day workshop on full-stack web development covering React, Node.js, and deployment with hands-on projects.",
                    "Technical", "Workshop",
                    "2026-05-30", "09:00",
                    "IT Block, SRM Valliammai Engineering College, Chennai",
                    "Laptop with Node.js and VS Code pre-installed required.",
                    "Certificate of completion + GitHub portfolio review.",
                    60, "2026-05-26",
                ),
                (
                    "Inter-College Cricket League — Chennai",
                    "T20 cricket tournament open to Chennai colleges. Round-robin group stage followed by knockout semifinals and final.",
                    "Sports", "Tournament",
                    "2026-06-07", "06:30",
                    "Chepauk Cricket Ground Practice Nets, Chennai",
                    "Squad of 15 per team. All players must be currently enrolled students.",
                    "Winner: ₹10,000 + trophy. Runner-up: ₹5,000.",
                    180, "2026-06-01",
                ),

                # ── MADURAI ───────────────────────────────────
                (
                    "Thiagarajar CodeBattle",
                    "Competitive programming contest organised by Thiagarajar College of Engineering with problems across three difficulty tiers — beginner, intermediate, and expert.",
                    "Technical", "Hackathon",
                    "2026-05-17", "10:00",
                    "Computer Centre, Thiagarajar College of Engineering, Madurai",
                    "Individual competition. Only ACM-ICPC style rules apply.",
                    "₹12,000 prize pool. Top 10 get cash awards.",
                    120, "2026-05-13",
                ),
                (
                    "Madurai Kamaraj Science Expo",
                    "Annual science exhibition and model-making competition for undergraduate students with categories in physics, chemistry, biology, and environmental science.",
                    "Technical", "Symposium",
                    "2026-06-02", "09:00",
                    "Science Block, Madurai Kamaraj University, Madurai",
                    "Projects must be original. Submit synopsis 5 days in advance.",
                    "Best project: ₹6,000. Category winners: ₹3,000 each.",
                    300, "2026-05-28",
                ),
                (
                    "Tamil Classical Dance Competition — TCE",
                    "Bharatanatyam and Kuchipudi solo competition celebrating classical heritage, open to students of all Tamil Nadu colleges.",
                    "Non-Technical", "Dance",
                    "2026-05-25", "17:00",
                    "Auditorium, Thiagarajar College of Engineering, Madurai",
                    "Performance 5–8 minutes. Costume and music to be arranged by contestant.",
                    "Gold, Silver, Bronze trophies + cash awards.",
                    80, "2026-05-21",
                ),
                (
                    "NMSSVN Sports Meet 2026",
                    "Annual inter-college athletics and sports meet with events in track & field, volleyball, basketball, and kabaddi.",
                    "Sports", "Tournament",
                    "2026-06-10", "07:00",
                    "Sports Complex, NMSSVN College, Madurai",
                    "Institutional letter required. One team per college per sport.",
                    "Best college: rolling trophy + ₹10,000.",
                    350, "2026-06-05",
                ),

                # ── TIRUCHIRAPPALLI ───────────────────────────
                (
                    "NIT Trichy Pragyan Tech Fest",
                    "South India's largest student-run technical festival at NIT Tiruchirappalli featuring robotics, coding, circuit design, and AI challenges.",
                    "Technical", "Symposium",
                    "2026-06-26", "09:00",
                    "Main Campus, NIT Tiruchirappalli",
                    "Online pre-qualification for select events. Check official portal.",
                    "Total prize pool: ₹2,00,000 across all events.",
                    2000, "2026-06-20",
                ),
                (
                    "SASTRA Cyber Security Workshop",
                    "Two-day intensive workshop on ethical hacking, penetration testing, and CTF challenges conducted by SASTRA Deemed University.",
                    "Technical", "Workshop",
                    "2026-05-22", "09:00",
                    "Computing Lab 3, SASTRA Deemed University, Thanjavur",
                    "Basic Linux knowledge required. Bring own laptop.",
                    "Certificate + mentorship session with cybersecurity professionals.",
                    50, "2026-05-18",
                ),
                (
                    "Trichy Quiz Bowl — BHEL Institute",
                    "General knowledge and current affairs quiz competition for college students with rounds on science, history, sports, and culture.",
                    "Non-Technical", "Quiz",
                    "2026-05-31", "10:00",
                    "Conference Hall, BHEL Institute of Power, Tiruchirappalli",
                    "Teams of 2. Open to all colleges. No electronics during quiz.",
                    "Winner: ₹5,000 + trophy. Runner-up: ₹2,500.",
                    60, "2026-05-27",
                ),

                # ── VELLORE ───────────────────────────────────
                (
                    "VIT Gravitas Tech Summit",
                    "Premier annual tech summit at VIT Vellore featuring workshops, expert talks, and competitions in AI, blockchain, IoT, and space technology.",
                    "Technical", "Symposium",
                    "2026-07-05", "09:00",
                    "Anna Auditorium, VIT University, Vellore",
                    "Register for individual events on the Gravitas portal.",
                    "Total prize pool exceeds ₹5,00,000.",
                    5000, "2026-06-28",
                ),
                (
                    "CMC Vellore Health Awareness Quiz",
                    "Medical and health-sciences quiz for undergraduate students, organised by Christian Medical College Vellore student council.",
                    "Non-Technical", "Quiz",
                    "2026-06-03", "11:00",
                    "Lecture Theatre, Christian Medical College, Vellore",
                    "Teams of 3. Open to any discipline.",
                    "Prizes + certificates for top 3 teams.",
                    75, "2026-05-30",
                ),

                # ── SALEM ─────────────────────────────────────
                (
                    "Salem AI Ideathon — SSIT",
                    "A 12-hour ideation sprint where participants pitch AI-driven solutions for agriculture, healthcare, and smart city challenges relevant to Salem district.",
                    "Technical", "Hackathon",
                    "2026-06-08", "09:00",
                    "Seminar Hall, Sri Sai Institute of Technology, Salem",
                    "Teams of 2–3. Present a 10-minute pitch + demo.",
                    "Best idea: ₹8,000 + incubation support.",
                    100, "2026-06-04",
                ),
                (
                    "Salem Inter-College Volleyball",
                    "Men's and women's volleyball tournament for Salem district colleges with round-robin group stages and knockout finals.",
                    "Sports", "Tournament",
                    "2026-05-28", "08:00",
                    "Indoor Stadium, Government Arts College, Salem",
                    "12-player squad per team. College bonafide required.",
                    "Winner: ₹6,000 + trophy per category.",
                    160, "2026-05-23",
                ),

                # ── TIRUNELVELI ───────────────────────────────
                (
                    "St. Xavier's Literary Fest",
                    "Annual literary festival featuring elocution, creative writing, poetry slam, and debate competitions in Tamil and English.",
                    "Non-Technical", "Cultural",
                    "2026-06-13", "10:00",
                    "Ignatius Auditorium, St. Xavier's College, Tirunelveli",
                    "Register for individual competitions separately. Tamil and English tracks.",
                    "Overall champion college: ₹10,000 rolling shield.",
                    200, "2026-06-09",
                ),
                (
                    "Tirunelveli Robotics Challenge — TKMCE",
                    "Line-following, maze-solving, and obstacle-avoidance robotics competition for undergrad engineering teams.",
                    "Technical", "Tournament",
                    "2026-06-21", "09:30",
                    "Electronics Lab, TKM College of Engineering, Kollam Road, Tirunelveli",
                    "Teams of 2–3. Robots must fit within 30x30 cm box.",
                    "Winner: ₹7,000 + certificate of excellence.",
                    70, "2026-06-17",
                ),

                # ── ERODE ─────────────────────────────────────
                (
                    "Bannari Amman Techno Expo",
                    "Project exposition and paper presentation event at Bannari Amman Institute of Technology celebrating student innovation in engineering and technology.",
                    "Technical", "Symposium",
                    "2026-06-17", "09:00",
                    "Exhibit Hall, Bannari Amman Institute of Technology, Sathyamangalam, Erode",
                    "Max 3 members per project. Models and working prototypes preferred.",
                    "Best project: ₹9,000. Top 3 entries: certificates.",
                    180, "2026-06-12",
                ),
                (
                    "Erode Football Cup — GEC",
                    "Annual inter-college football tournament for men's and women's teams from Erode district colleges.",
                    "Sports", "Tournament",
                    "2026-05-20", "07:30",
                    "Main Ground, Government Engineering College, Erode",
                    "Squad of 11 + 4 substitutes. College photo ID required.",
                    "Winner: ₹8,000 + trophy. Runner-up: ₹4,000.",
                    220, "2026-05-16",
                ),

            ]

            conn.executemany(
                """
                INSERT INTO events (
                    title, description, category, event_type, date, time, venue,
                    rules, prizes, max_participants, registration_deadline, created_by, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
                """,
                [item + (datetime.utcnow().isoformat(),) for item in sample_events],
            )

        conn.commit()
