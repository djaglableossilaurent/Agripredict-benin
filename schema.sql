-- AgriPredict Bénin, schéma de la base Supabase
DROP TABLE IF EXISTS recoltes_benin;
DROP TABLE IF EXISTS agri_benin_fao;

CREATE TABLE agri_benin_fao (
    annee INT PRIMARY KEY,
    rendement_cereales_kg_ha NUMERIC NOT NULL,
    production_cereales_tonnes NUMERIC NOT NULL,
    superficie_cereales_ha NUMERIC NOT NULL,
    source TEXT DEFAULT 'FAOSTAT via API Banque Mondiale',
    maj_le TIMESTAMPTZ DEFAULT now()
);

ALTER TABLE agri_benin_fao ENABLE ROW LEVEL SECURITY;

-- Lecture publique uniquement. Aucune règle d'écriture n'est définie.
-- Seule la clé service_role peut insérer ou modifier car elle ignore ces règles.
CREATE POLICY "Lecture publique" ON agri_benin_fao FOR SELECT USING (true);

-- Droits d'accès obligatoires sur les projets Supabase récents
GRANT USAGE ON SCHEMA public TO anon, service_role;
GRANT SELECT ON public.agri_benin_fao TO anon;
GRANT SELECT, INSERT, UPDATE ON public.agri_benin_fao TO service_role;
