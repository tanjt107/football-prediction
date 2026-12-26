from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .schemas import (
    MetaResponse,
    ResultMatch,
    ScheduleMatch,
    SimulationDetailResponse,
    SimulationRow,
    SimulationSummary,
    TeamRatingRow,
)

HKT = timezone(timedelta(hours=8))

_CLUBS = [
    (1, 1, "101", "阿仙奴", "Arsenal", 11, "英格蘭超級聯賽", "England Premier League", "GB1", 2.40, 0.81, 83.2),
    (2, -1, "102", "曼城", "Manchester City", 281, "英格蘭超級聯賽", "England Premier League", "GB1", 2.52, 0.88, 82.5),
    (3, 0, "103", "利物浦", "Liverpool", 31, "英格蘭超級聯賽", "England Premier League", "GB1", 2.38, 0.87, 81.4),
    (4, 2, "104", "皇家馬德里", "Real Madrid", 418, "西班牙甲組聯賽", "Spain La Liga", "ES1", 2.35, 0.92, 80.1),
    (5, 1, "105", "巴塞隆拿", "FC Barcelona", 131, "西班牙甲組聯賽", "Spain La Liga", "ES1", 2.45, 0.97, 79.4),
    (6, 1, "115", "傑志", "Kitchee SC", 19194, "香港超級聯賽", "Hong Kong Premier League", "HGKG", 1.04, 1.71, 33.4),
    (7, -1, "116", "理文", "Lee Man FC", 62506, "香港超級聯賽", "Hong Kong Premier League", "HGKG", 0.99, 1.81, 30.2),
]

_INTL = [
    (1, 0, "Spain", "西班牙", "Spain", 3375, 2.40, 0.84, 82.8),
    (2, 0, "Argentina", "阿根廷", "Argentina", 3437, 2.28, 0.83, 81.9),
    (3, 1, "France", "法國", "France", 3377, 2.26, 0.88, 80.5),
    (4, 2, "Japan", "日本", "Japan", 3435, 1.91, 1.04, 71.4),
    (5, 1, "Hong Kong", "香港", "Hong Kong", 14569, 0.81, 2.13, 19.6),
]


class MockRepository:
    def __init__(self) -> None:
        self.now = datetime.now(HKT)
        ts = self.now.strftime("%Y-%m-%d %H:%M")

        self._clubs = [
            TeamRatingRow(
                rank=r, rank_7d_diff=d, solver_id=sid, team_type="Club", name=zh, name_en=en,
                transfermarkt_id=tm, league_name=lzh, league_name_en=len_, league_transfermarkt_id=ltm,
                offence=off, defence=defn, rating=rt, updated_at=ts,
            )
            for r, d, sid, zh, en, tm, lzh, len_, ltm, off, defn, rt in _CLUBS
        ]
        self._intl = [
            TeamRatingRow(
                rank=r, rank_7d_diff=d, solver_id=sid, team_type="International", name=zh, name_en=en,
                transfermarkt_id=tm, offence=off, defence=defn, rating=rt, updated_at=ts,
            )
            for r, d, sid, zh, en, tm, off, defn, rt in _INTL
        ]
        self._schedule = [
            ScheduleMatch(
                match_id="mock-sch-1", kick_off_time=(self.now + timedelta(hours=4)).strftime("%Y-%m-%d %H:%M"),
                league_name="英格蘭超級聯賽", league_name_en="England Premier League", league_transfermarkt_id="GB1",
                home_name="阿仙奴", home_name_en="Arsenal", home_transfermarkt_id=11,
                away_name="利物浦", away_name_en="Liverpool", away_transfermarkt_id=31,
                home_rating=83.2, away_rating=81.4, home_exp=1.68, away_exp=1.24,
                prob_home=0.471, prob_draw=0.258, prob_away=0.271,
                hkjc_home=2.15, hkjc_draw=3.35, hkjc_away=2.90, update_at=ts,
            ),
            ScheduleMatch(
                match_id="mock-sch-2", kick_off_time=(self.now + timedelta(hours=26)).strftime("%Y-%m-%d %H:%M"),
                league_name="香港超級聯賽", league_name_en="Hong Kong Premier League", league_transfermarkt_id="HGKG",
                home_name="傑志", home_name_en="Kitchee SC", home_transfermarkt_id=19194,
                away_name="理文", away_name_en="Lee Man FC", away_transfermarkt_id=62506,
                home_rating=33.4, away_rating=30.2, home_exp=1.55, away_exp=1.18,
                prob_home=0.455, prob_draw=0.265, prob_away=0.280,
                hkjc_home=1.92, hkjc_draw=3.40, hkjc_away=3.30, update_at=ts,
            ),
        ]
        self._results = [
            ResultMatch(
                match_id="mock-res-1", match_date=(self.now - timedelta(days=1)).strftime("%Y-%m-%d %H:%M"),
                league_name="英格蘭超級聯賽", league_name_en="England Premier League", league_transfermarkt_id="GB1",
                home_name="阿仙奴", home_name_en="Arsenal", home_transfermarkt_id=11,
                away_name="曼城", away_name_en="Manchester City", away_transfermarkt_id=281,
                prob_home=0.46, prob_draw=0.26, prob_away=0.28,
                home_goals=2, away_goals=1, home_adj=2.0, away_adj=1.0, home_xg=1.94, away_xg=1.12,
            ),
            ResultMatch(
                match_id="mock-res-2", match_date=(self.now - timedelta(days=2)).strftime("%Y-%m-%d %H:%M"),
                league_name="西班牙甲組聯賽", league_name_en="Spain La Liga", league_transfermarkt_id="ES1",
                home_name="皇家馬德里", home_name_en="Real Madrid", home_transfermarkt_id=418,
                away_name="巴塞隆拿", away_name_en="FC Barcelona", away_transfermarkt_id=131,
                prob_home=0.44, prob_draw=0.25, prob_away=0.31,
                home_goals=1, away_goals=1, home_adj=1.0, away_adj=1.0, home_xg=1.42, away_xg=1.35,
            ),
        ]
        self._sims = {
            "England Premier League": SimulationDetailResponse(
                meta=SimulationSummary(
                    league_key="England Premier League", name="英格蘭超級聯賽",
                    name_en="England Premier League", transfermarkt_id="GB1", category="league", updated_at=ts,
                ),
                rows=[
                    SimulationRow(
                        name="阿仙奴", name_en="Arsenal", transfermarkt_id=11, rating=83.2,
                        offence=2.40, defence=0.81, projected_points=84.2, projected_gd=44.5,
                        positions={"_1": 0.42, "_2": 0.30, "_3": 0.18, "_4": 0.07},
                        rounds={"champion": 0.42, "top_4": 0.97, "relegation": 0.0},
                    ),
                    SimulationRow(
                        name="曼城", name_en="Manchester City", transfermarkt_id=281, rating=82.5,
                        offence=2.52, defence=0.88, projected_points=81.6, projected_gd=40.2,
                        positions={"_1": 0.31, "_2": 0.32, "_3": 0.22, "_4": 0.09},
                        rounds={"champion": 0.31, "top_4": 0.94, "relegation": 0.0},
                    ),
                    SimulationRow(
                        name="利物浦", name_en="Liverpool", transfermarkt_id=31, rating=81.4,
                        offence=2.38, defence=0.87, projected_points=79.4, projected_gd=37.1,
                        positions={"_1": 0.21, "_2": 0.25, "_3": 0.29, "_4": 0.16},
                        rounds={"champion": 0.21, "top_4": 0.91, "relegation": 0.0},
                    ),
                ],
                round_columns=["champion", "top_4", "relegation"],
                position_count=20,
            ),
            "Europe UEFA Champions League": SimulationDetailResponse(
                meta=SimulationSummary(
                    league_key="Europe UEFA Champions League", name="歐洲聯賽冠軍盃",
                    name_en="UEFA Champions League", transfermarkt_id="CL", category="cup", updated_at=ts,
                ),
                rows=[
                    SimulationRow(
                        name="阿仙奴", name_en="Arsenal", transfermarkt_id=11, rating=83.2,
                        projected_points=18.5, projected_gd=13.2,
                        rounds={"round_of_16": 0.96, "quarter_finals": 0.72, "semi_finals": 0.48, "final": 0.31, "winner": 0.21},
                    ),
                    SimulationRow(
                        name="皇家馬德里", name_en="Real Madrid", transfermarkt_id=418, rating=80.1,
                        projected_points=17.4, projected_gd=11.0,
                        rounds={"round_of_16": 0.94, "quarter_finals": 0.66, "semi_finals": 0.42, "final": 0.27, "winner": 0.17},
                    ),
                ],
                round_columns=["round_of_16", "quarter_finals", "semi_finals", "final", "winner"],
                position_count=0,
            ),
        }

    def get_meta(self) -> MetaResponse:
        return MetaResponse(
            data_source="mock",
            last_updated=self.now.strftime("%Y-%m-%d %H:%M"),
            simulations=self.list_simulations(),
        )

    def get_schedule(self) -> list[ScheduleMatch]:
        return self._schedule

    def get_results(self, days: int = 14) -> list[ResultMatch]:
        cutoff = (self.now - timedelta(days=days)).strftime("%Y-%m-%d %H:%M")
        return [r for r in self._results if r.match_date >= cutoff]

    def get_ratings(self, team_type: str = "Club") -> list[TeamRatingRow]:
        return self._clubs if team_type == "Club" else self._intl

    def list_simulations(self) -> list[SimulationSummary]:
        return [s.meta for s in self._sims.values()]

    def get_simulation(self, league_key: str) -> SimulationDetailResponse | None:
        return self._sims.get(league_key)
