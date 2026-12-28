-- Fix corrupted is_neutral flags previously populated from FootyStats `no_home_away`,
-- which marked 96% of club cups, 100% of internationals, and league playoff rounds as neutral.
-- Only genuine single-host finals tournaments and neutral-site super cups remain is_neutral = true.

update public.matches m
set is_neutral = (
  l.footystats_name in (
    'International World Cup',
    'International FIFA World Cup 2022 Qatar',
    'International UEFA Euro Championship',
    'International Copa America',
    'International Africa Cup of Nations',
    'International AFC Asian Cup',
    'International CONCACAF Gold Cup',
    'International Gulf Cup of Nations',
    'International EAFF E1 Football Championship',
    'International WC Qualification Intercontinental Playoffs',
    'International FIFA Club World Cup',
    'Europe UEFA Super Cup',
    'England Community Shield',
    'Spain Supercopa de Espana',
    'Italy Supercoppa Italiana',
    'France Trophee des Champions - Super Cup',
    'Portugal Portuguese Super Cup',
    'Argentina Supercopa Argentina',
    'Japan Super Cup',
    'Saudi Arabia Super Cup',
    'Chile Super Cup',
    'China Super Cup',
    'Mexico Campeón de Campeones'
  )
)
from public.leagues l
where m.league_id = l.id
  and m.is_neutral is distinct from (
    l.footystats_name in (
      'International World Cup',
      'International FIFA World Cup 2022 Qatar',
      'International UEFA Euro Championship',
      'International Copa America',
      'International Africa Cup of Nations',
      'International AFC Asian Cup',
      'International CONCACAF Gold Cup',
      'International Gulf Cup of Nations',
      'International EAFF E1 Football Championship',
      'International WC Qualification Intercontinental Playoffs',
      'International FIFA Club World Cup',
      'Europe UEFA Super Cup',
      'England Community Shield',
      'Spain Supercopa de Espana',
      'Italy Supercoppa Italiana',
      'France Trophee des Champions - Super Cup',
      'Portugal Portuguese Super Cup',
      'Argentina Supercopa Argentina',
      'Japan Super Cup',
      'Saudi Arabia Super Cup',
      'Chile Super Cup',
      'China Super Cup',
      'Mexico Campeón de Campeones'
    )
  );
