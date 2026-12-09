from datetime import datetime, time, timedelta
from dataclasses import dataclass
from typing import List, Tuple


@dataclass
class TimePunch:
    action: str  # 'IN' or 'OUT'
    timestamp: datetime


@dataclass
class ShiftSegment:
    clock_in: datetime
    clock_out: datetime

    @property
    def duration(self) -> timedelta:
        return self.clock_out - self.clock_in


class SplitShiftCalculator:
    def __init__(self, daily_standard_hours: float = 8.0, split_threshold_minutes: int = 60):
        # A break longer than split_threshold_minutes defines a split shift
        self.daily_standard_hours = timedelta(hours=daily_standard_hours)
        self.split_threshold = timedelta(minutes=split_threshold_minutes)

    def parse_punches(self, punches: List[TimePunch]) -> List[ShiftSegment]:
        """Pair chronological IN/OUT punches into active working segments."""
        sorted_punches = sorted(punches, key=lambda p: p.timestamp)
        segments: List[ShiftSegment] = []
        current_in = None

        for punch in sorted_punches:
            if punch.action == "IN":
                if current_in is not None:
                    raise ValueError(f"Consecutive clock-in without clock-out at {punch.timestamp}")
                current_in = punch.timestamp
            elif punch.action == "OUT":
                if current_in is None:
                    raise ValueError(f"Clock-out without preceding clock-in at {punch.timestamp}")
                segments.append(ShiftSegment(clock_in=current_in, clock_out=punch.timestamp))
                current_in = None

        if current_in is not None:
            raise ValueError("Unmatched clock-in detected; shift is still open.")

        return segments

    def calculate_day_summary(self, punches: List[TimePunch]) -> dict:
        segments = self.parse_punches(punches)
        if not segments:
            return {"total_worked": timedelta(0), "break_time": timedelta(0), "is_split": False}

        total_worked = sum((seg.duration for seg in segments), timedelta(0))

        # Calculate unpaid gaps between consecutive segments
        total_gap = timedelta(0)
        is_split = False
        gaps = []

        for i in range(len(segments) - 1):
            gap = segments[i + 1].clock_in - segments[i].clock_out
            total_gap += gap
            gaps.append(gap)
            if gap >= self.split_threshold:
                is_split = True

        # Overtime calculation against standard daily hours
        regular_hours = min(total_worked, self.daily_standard_hours)
        overtime_hours = max(timedelta(0), total_worked - self.daily_standard_hours)

        return {
            "segments_count": len(segments),
            "total_worked": total_worked,
            "total_break_time": total_gap,
            "is_split_shift": is_split,
            "regular_hours": regular_hours,
            "overtime_hours": overtime_hours,
            "gaps": gaps,
        }


def format_td(td: timedelta) -> str:
    total_seconds = int(td.total_seconds())
    hours, remainder = divmod(total_seconds, 3600)
    minutes = remainder // 60
    return f"{hours:02d}h {minutes:02d}m"


def main():
    # Scenario: Restaurant worker with lunch and dinner service shifts on 2025-05-10
    # Lunch:  11:30 - 15:00 (3.5h)
    # Break:  15:00 - 18:30 (3.5h gap -> triggers split shift)
    # Dinner: 18:30 - 23:30 (5.0h)
    # Total:  8.5h worked (8.0h regular, 0.5h overtime)
    base_date = datetime(2025, 5, 10)

    raw_punches = [
        TimePunch("IN", base_date.replace(hour=11, minute=30)),
        TimePunch("OUT", base_date.replace(hour=15, minute=0)),
        TimePunch("IN", base_date.replace(hour=18, minute=30)),
        TimePunch("OUT", base_date.replace(hour=23, minute=30)),
    ]

    calculator = SplitShiftCalculator(daily_standard_hours=8.0, split_threshold_minutes=90)
    summary = calculator.calculate_day_summary(raw_punches)

    print("=== Split Shift Calculation Report ===")
    print(f"Date:                  {base_date.strftime('%Y-%m-%d')}")
    print(f"Total Work Segments:   {summary['segments_count']}")
    print(f"Total Worked Duration: {format_td(summary['total_worked'])}")
    print(f"Total Break/Gap Time:  {format_td(summary['total_break_time'])}")
    print(f"Split Shift Detected:  {'YES' if summary['is_split_shift'] else 'NO'}")
    print(f"Regular Hours:         {format_td(summary['regular_hours'])}")
    print(f"Overtime Hours:        {format_td(summary['overtime_hours'])}")

    # Print individual segments
    segments = calculator.parse_punches(raw_punches)
    print("\n--- Shift Breakdown ---")
    for idx, seg in enumerate(segments, 1):
        start_str = seg.clock_in.strftime("%H:%M")
        end_str = seg.clock_out.strftime("%H:%M")
        print(f"Segment {idx}: {start_str} - {end_str} ({format_td(seg.duration)})")


if __name__ == "__main__":
    main()
