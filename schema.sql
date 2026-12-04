-- AgriPredict Benin : schema Supabase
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

-- Lecture publique uniquement. Aucune policy d'ecriture :
-- seule la cle service_role (qui ignore RLS) peut inserer ou modifier.
CREATE POLICY "Lecture publique" ON agri_benin_fao FOR SELECT USING (true);
