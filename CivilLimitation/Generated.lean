import CivilLimitation.Basic

set_option maxHeartbeats 0
set_option maxRecDepth 20000

namespace CivilLimitation.Generated

open CivilLimitation

/- Corpus commit `736055ecb1cecf8a1a739a04ae59545ebcbd44fd`. -/

def limitationYears : List Limitation := [
  { code := 2570000, headingOrdinal := 1, part := 1, index := 1, line := 4751, length := { num := 3, den := 1, span := Span.year }, excluded := false },
  { code := 2580000, headingOrdinal := 1, part := 2, index := 1, line := 4760, length := { num := 1, den := 1, span := Span.year }, excluded := false },
  { code := 2580000, headingOrdinal := 1, part := 5, index := 2, line := 4799, length := { num := 4, den := 1, span := Span.year }, excluded := false },
  { code := 3620000, headingOrdinal := 1, part := 4, index := 1, line := 6503, length := { num := 1, den := 1, span := Span.year }, excluded := false },
  { code := 6810000, headingOrdinal := 1, part := 1, index := 1, line := 11333, length := { num := 1, den := 1, span := Span.year }, excluded := false },
  { code := 7280000, headingOrdinal := 1, part := 1, index := 1, line := 12035, length := { num := 1, den := 1, span := Span.year }, excluded := false },
  { code := 7860000, headingOrdinal := 1, part := 1, index := 1, line := 12788, length := { num := 1, den := 1, span := Span.year }, excluded := false },
  { code := 8630000, headingOrdinal := 1, part := 1, index := 1, line := 13841, length := { num := 1, den := 1, span := Span.year }, excluded := false },
  { code := 8630000, headingOrdinal := 1, part := 1, index := 2, line := 13841, length := { num := 3, den := 1, span := Span.year }, excluded := false },
  { code := 9250000, headingOrdinal := 1, part := 3, index := 1, line := 14615, length := { num := 1, den := 1, span := Span.year }, excluded := false },
  { code := 11060000, headingOrdinal := 1, part := 2, index := 1, line := 17102, length := { num := 1, den := 1, span := Span.year }, excluded := false },
  { code := 12930000, headingOrdinal := 1, part := 2, index := 1, line := 19829, length := { num := 1, den := 1, span := Span.year }, excluded := false },
]

def limitationMonths : List Limitation := []

theorem limitation_years_wf : limitationsOk limitationYears Span.year = true := by decide
theorem limitation_months_wf : limitationsOk limitationMonths Span.month = true := by decide

theorem limitation_year_count : limitationYears.length = 12 := rfl
theorem limitation_month_count : limitationMonths.length = 0 := rfl

end CivilLimitation.Generated
