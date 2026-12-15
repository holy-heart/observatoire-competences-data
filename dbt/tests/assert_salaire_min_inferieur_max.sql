-- Test : aucune offre ne doit avoir un salaire minimum supérieur au salaire maximum.
-- Le test échoue si cette requête renvoie au moins une ligne.
select offre_id, salaire_min, salaire_max
from {{ ref('fct_offres') }}
where salaire_min > salaire_max
