"""Initial demo seed data for AGENT TRIO (clearly flagged as demo seed)."""

from sqlalchemy.orm import Session

from app.models import (
    AgentActivity,
    BudgetItem,
    Event,
    Milestone,
    Task,
    VerificationCheck,
)


def seed_demo_data_if_empty(db: Session) -> None:
    """Populate SQLite with realistic college fest operations data if no events exist."""
    if db.query(Event).count() > 0:
        return

    aarohan = Event(
        code="FEST-201",
        name="Aarohan Annual Cultural Night",
        event_type="College Fest Mainstage",
        event_date="2026-12-18",
        start_time="17:30",
        end_time="22:30",
        location="North Campus Lawn, Main Gate",
        venue_name="Central Open-Air Amphitheatre",
        allocated_budget=185000,
        expected_attendees=1150,
        venue_capacity=1000,
        description=(
            "Flagship inter-collegiate cultural showcase featuring 6 band performances, "
            "pro-show headliner, LED backdrop rig, and student food stalls."
        ),
        special_requirements="3-phase backup generator, campus security perimeter, decibel cap by 22:30.",
        status="active",
        verification_status="failed",
        is_demo_seed=True,
    )

    hackathon = Event(
        code="HACK-104",
        name="Campus Builder Hackathon 2026",
        event_type="24-Hour Hackathon",
        event_date="2026-12-14",
        start_time="09:00",
        end_time="18:00",
        location="Academic Block C, Ground Wing",
        venue_name="Innovation Atrium & Labs 1-3",
        allocated_budget=100000,
        expected_attendees=240,
        venue_capacity=300,
        description=(
            "24-hour product engineering hackathon with mentor office hours, "
            "midnight meals, hardware checkout desk, and jury demo finals."
        ),
        special_requirements="High-density Wi-Fi APs, overnight building clearance, 65 power strips.",
        status="active",
        verification_status="verified",
        is_demo_seed=True,
    )

    workshop = Event(
        code="WORK-089",
        name="Production Design & Systems Workshop",
        event_type="Technical Workshop",
        event_date="2026-12-12",
        start_time="14:00",
        end_time="17:30",
        location="East Wing Convention Block",
        venue_name="Auditorium Annex B",
        allocated_budget=42000,
        expected_attendees=140,
        venue_capacity=160,
        description=(
            "Hands-on afternoon studio for student leads covering stage cueing, "
            "run-of-show spreadsheets, and vendor SLA audits."
        ),
        special_requirements="Dual HDMI stage switcher, lapel mics, printed run-of-show packets.",
        status="active",
        verification_status="needs_review",
        is_demo_seed=True,
    )

    db.add_all([aarohan, hackathon, workshop])
    db.flush()

    # Budget items
    db.add_all(
        [
            BudgetItem(
                event_id=aarohan.id,
                category="Stage, Sound & Line Array",
                planned_amount=72000,
                actual_amount=82000,
                vendor="Apex Pro Audio",
                notes="Added extra subwoofers per headliner rider (+₹10,000 variance)",
            ),
            BudgetItem(
                event_id=aarohan.id,
                category="Lighting & LED Truss",
                planned_amount=45000,
                actual_amount=44500,
                vendor="LumenStage Rentals",
                notes="Deposit cleared",
            ),
            BudgetItem(
                event_id=aarohan.id,
                category="Security & Barricading",
                planned_amount=28000,
                actual_amount=26000,
                vendor="Campus Guard Services",
                notes="18 marshals booked",
            ),
            BudgetItem(
                event_id=aarohan.id,
                category="Artist Hospitality & Greenroom",
                planned_amount=25000,
                actual_amount=14200,
                vendor="Local Hospitality",
                notes="Transport pending",
            ),
            BudgetItem(
                event_id=aarohan.id,
                category="Contingency Reserve",
                planned_amount=15000,
                actual_amount=0,
                vendor="Internal Hold",
                notes="Needs reallocation to cover sound overrun",
            ),
            BudgetItem(
                event_id=hackathon.id,
                category="Catering & Midnight Fuel",
                planned_amount=46000,
                actual_amount=44800,
                vendor="Mess & Co Catering",
                notes="4 meals + coffee bar confirmed",
            ),
            BudgetItem(
                event_id=hackathon.id,
                category="Prizes & Jury Honorarium",
                planned_amount=30000,
                actual_amount=30000,
                vendor="Student Council Treasury",
                notes="Escrow approved",
            ),
            BudgetItem(
                event_id=hackathon.id,
                category="Networking, Power & Badges",
                planned_amount=16000,
                actual_amount=14900,
                vendor="PrintLab & IT Desk",
                notes="Lanyards delivered",
            ),
            BudgetItem(
                event_id=hackathon.id,
                category="Contingency Reserve",
                planned_amount=8000,
                actual_amount=0,
                vendor="Internal Hold",
                notes="Unspent reserve",
            ),
            BudgetItem(
                event_id=workshop.id,
                category="AV & Recording Kit",
                planned_amount=18000,
                actual_amount=16500,
                vendor="Media Club",
                notes="Switcher confirmed",
            ),
            BudgetItem(
                event_id=workshop.id,
                category="Printed Workbooks & Kits",
                planned_amount=14000,
                actual_amount=11200,
                vendor="Campus Press",
                notes="150 copies queued",
            ),
            BudgetItem(
                event_id=workshop.id,
                category="Refreshments",
                planned_amount=10000,
                actual_amount=0,
                vendor="TBD",
                notes="Quote awaited",
            ),
        ]
    )

    # Tasks
    db.add_all(
        [
            Task(
                event_id=aarohan.id,
                title="Confirm 3-phase generator load test & diesel reserve",
                owner="Rohan Kulkarni (Tech Head)",
                category="Technical",
                due_at="2026-12-16 18:00",
                status="pending",
                priority="critical",
                dependency_label="Stage truss rigging",
            ),
            Task(
                event_id=aarohan.id,
                title="Resolve amphitheatre overflow seating / ticketing cap",
                owner="Meera Nair (Fest Convener)",
                category="Safety",
                due_at="2026-12-13 17:00",
                status="pending",
                priority="critical",
                dependency_label=None,
            ),
            Task(
                event_id=aarohan.id,
                title="De-conflict Headliner & Opening Band soundcheck slots",
                owner="Kabir Sen (Stage Manager)",
                category="Run-of-Show",
                due_at="2026-12-15 14:00",
                status="pending",
                priority="high",
                dependency_label="Audio load-in",
            ),
            Task(
                event_id=aarohan.id,
                title="Submit municipal noise-permit clearance to Dean office",
                owner="Ananya Verma (Admin)",
                category="Compliance",
                due_at="2026-12-11 16:00",
                status="completed",
                priority="high",
                dependency_label=None,
            ),
            Task(
                event_id=aarohan.id,
                title="Lock barricade layout for stage pit & emergency exits",
                owner="Vikram Joshi (Security)",
                category="Safety",
                due_at="2026-12-15 19:00",
                status="completed",
                priority="medium",
                dependency_label=None,
            ),
            Task(
                event_id=hackathon.id,
                title="Stress-test 240-device Wi-Fi VLAN in Innovation Atrium",
                owner="Siddharth Rao (Infra)",
                category="Technical",
                due_at="2026-12-13 15:00",
                status="completed",
                priority="high",
                dependency_label=None,
            ),
            Task(
                event_id=hackathon.id,
                title="Finalize mentor check-in roster & judging rubric packets",
                owner="Diya Menon (Program Lead)",
                category="Program",
                due_at="2026-12-13 18:00",
                status="completed",
                priority="medium",
                dependency_label=None,
            ),
            Task(
                event_id=hackathon.id,
                title="Confirm overnight security guard shift handover",
                owner="Arjun Patel (Ops)",
                category="Safety",
                due_at="2026-12-13 20:00",
                status="pending",
                priority="medium",
                dependency_label="Overnight clearance",
            ),
            Task(
                event_id=workshop.id,
                title="Assign stage floor runner & Q&A mic handler",
                owner="Unassigned",
                category="Staffing",
                due_at="2026-12-11 18:00",
                status="pending",
                priority="high",
                dependency_label=None,
            ),
            Task(
                event_id=workshop.id,
                title="Confirm catering vendor for 140 snack boxes",
                owner="Priya Iyer (Hospitality)",
                category="Hospitality",
                due_at="2026-12-11 12:00",
                status="pending",
                priority="medium",
                dependency_label=None,
            ),
            Task(
                event_id=workshop.id,
                title="Verify projector throw & backup clicker batteries",
                owner="Nikhil Das (AV)",
                category="Technical",
                due_at="2026-12-11 17:00",
                status="completed",
                priority="low",
                dependency_label=None,
            ),
        ]
    )

    # Milestones
    db.add_all(
        [
            Milestone(
                event_id=workshop.id,
                title="Speaker deck lock & AV switcher test",
                due_date="2026-12-11",
                time_label="17:00",
                owner_role="AV Lead",
                status="at_risk",
            ),
            Milestone(
                event_id=workshop.id,
                title="Doors open — Design & Systems Workshop",
                due_date="2026-12-12",
                time_label="13:30",
                owner_role="Floor Lead",
                status="upcoming",
            ),
            Milestone(
                event_id=hackathon.id,
                title="Atrium power & network sign-off",
                due_date="2026-12-13",
                time_label="19:00",
                owner_role="Infra Lead",
                status="on_track",
            ),
            Milestone(
                event_id=hackathon.id,
                title="Hackathon kickoff & problem reveal",
                due_date="2026-12-14",
                time_label="09:00",
                owner_role="Program Lead",
                status="upcoming",
            ),
            Milestone(
                event_id=aarohan.id,
                title="Stage truss & line-array load-in",
                due_date="2026-12-17",
                time_label="08:00",
                owner_role="Stage Manager",
                status="at_risk",
            ),
            Milestone(
                event_id=aarohan.id,
                title="Gates open — Aarohan Cultural Night",
                due_date="2026-12-18",
                time_label="16:45",
                owner_role="Fest Convener",
                status="blocked",
            ),
        ]
    )

    # Verification checks (Devil's Advocate)
    db.add_all(
        [
            VerificationCheck(
                event_id=aarohan.id,
                rule_code="CAP-001",
                title="Expected attendance exceeds venue capacity by 150",
                severity="critical",
                status="failed",
                source="deterministic",
                explanation=(
                    "Expected attendees (1,150) exceed Central Open-Air Amphitheatre "
                    "certified capacity (1,000) by 15%. Entry bottleneck and egress violation risk."
                ),
                suggested_correction=(
                    "Cap registration at 980 passes or relocate overflow to Main Quad simulcast zone."
                ),
                acknowledged=False,
            ),
            VerificationCheck(
                event_id=aarohan.id,
                rule_code="SCH-003",
                title="Soundcheck window overlap between Headliner & Band 4",
                severity="critical",
                status="failed",
                source="deterministic",
                explanation=(
                    "Workhorse schedule places Headliner rig check (15:30–16:30) overlapping "
                    "with Campus Fusion Band soundcheck (16:00–16:45) on Stage A."
                ),
                suggested_correction=(
                    "Shift Campus Fusion Band to 14:45–15:25 and add 10-minute changeover buffer."
                ),
                acknowledged=False,
            ),
            VerificationCheck(
                event_id=aarohan.id,
                rule_code="BUD-002",
                title="Sound category actual spend exceeds planned by ₹10,000",
                severity="warning",
                status="warning",
                source="deterministic",
                explanation=(
                    "Stage, Sound & Line Array actuals reached ₹82,000 against ₹72,000 planned, "
                    "consuming 67% of the event contingency reserve."
                ),
                suggested_correction=(
                    "Run Change Impact Engine to formally reallocate ₹10,000 from Contingency Reserve."
                ),
                acknowledged=False,
            ),
            VerificationCheck(
                event_id=workshop.id,
                rule_code="OWN-001",
                title="1 high-priority task has no assigned owner",
                severity="warning",
                status="failed",
                source="deterministic",
                explanation=(
                    "Task 'Assign stage floor runner & Q&A mic handler' is due 2026-12-11 18:00 "
                    "with owner set to Unassigned."
                ),
                suggested_correction="Assign an available volunteer lead before run-of-show lock.",
                acknowledged=False,
            ),
            VerificationCheck(
                event_id=hackathon.id,
                rule_code="ALL-PASS",
                title="Budget, capacity, schedule & mandatory safety checks passed",
                severity="info",
                status="passed",
                source="deterministic",
                explanation=(
                    "240 attendees within 300 capacity; planned budget ₹1,00,000 balanced; "
                    "no schedule overlaps detected."
                ),
                suggested_correction="",
                acknowledged=True,
            ),
        ]
    )

    # Agent Activity
    db.add_all(
        [
            AgentActivity(
                event_id=aarohan.id,
                agent_name="Devil's Advocate",
                action_summary="Flagged 2 critical violations (CAP-001, SCH-003) and 1 budget variance",
                detail="Plan marked FAILED pending organiser resolution and capacity cap.",
            ),
            AgentActivity(
                event_id=aarohan.id,
                agent_name="Workhorse",
                action_summary="Recorded ₹10,000 vendor quote variance on Stage, Sound & Line Array",
                detail="Apex Pro Audio revised invoice logged at ₹82,000.",
            ),
            AgentActivity(
                event_id=hackathon.id,
                agent_name="Devil's Advocate",
                action_summary="Independently verified Hackathon schedule and ₹1,00,000 budget",
                detail="All deterministic arithmetic and timeline checks passed.",
            ),
            AgentActivity(
                event_id=workshop.id,
                agent_name="Mastermind",
                action_summary="Generated 3-phase production checklist for Auditorium Annex B",
                detail="Allocated ₹42,000 across AV, print kits, and refreshments.",
            ),
        ]
    )

    db.commit()
