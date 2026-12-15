-- Une ligne par compétence normalisée (le seed contient plusieurs alias par compétence).
select distinct
    competence,
    famille
from {{ ref('ref_competences') }}
