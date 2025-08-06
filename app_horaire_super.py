import streamlit as st
import pandas as pd
from datetime import datetime, time, timedelta
import base64
from io import BytesIO
from itertools import combinations

# Configuration de la page
st.set_page_config(
    page_title="Planificateur d'Horaires Équestres",
    page_icon="🐴",
    layout="wide"
)

# CSS pour le calendrier visuel
st.markdown("""
<style>
    .calendar-container {
        overflow-x: auto;
        margin: 20px 0;
    }
    .calendar-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 12px;
        background-color: white;
    }
    .calendar-table th {
        background-color: #2e7d32;
        color: white;
        padding: 12px;
        text-align: center;
        position: sticky;
        top: 0;
        font-weight: bold;
        font-size: 14px;
        letter-spacing: 0.5px;
        z-index: 20;
    }
    .calendar-table td {
        border: 1px solid #ddd;
        position: relative;
        height: 60px !important;
        padding: 0 !important;
        vertical-align: top;
    }
    .calendar-table tbody tr {
        height: 60px !important;
    }
    .calendar-table tbody tr:nth-child(even) {
        background-color: rgba(0,0,0,0.02);
    }
    .calendar-table tbody tr:hover {
        background-color: rgba(33, 150, 243, 0.1);
    }
    .time-header {
        background-color: #37474f;
        color: white;
        font-weight: bold;
        width: 80px;
        text-align: center;
        position: sticky;
        left: 0;
        font-size: 14px;
        letter-spacing: 0.5px;
        border-right: 2px solid #263238;
        box-shadow: 2px 0 4px rgba(0,0,0,0.1);
        z-index: 10;
    }
    th.time-header {
        z-index: 30;
        background-color: #1b5e20 !important;
    }
    tr:hover .time-header {
        background-color: #263238;
        transform: scale(1.02);
        transition: all 0.2s ease;
    }
    .course-block {
        border-radius: 3px;
        padding: 4px;
        margin: 1px;
        font-size: 12px;
        line-height: 1.4;
        box-shadow: 0 1px 3px rgba(0,0,0,0.2);
        transition: all 0.2s ease;
        cursor: pointer;
    }
    .course-block:hover {
        box-shadow: 0 2px 6px rgba(0,0,0,0.3);
        transform: translateY(-1px);
        z-index: 20 !important;
    }
    .course-block small {
        line-height: 1.2;
        opacity: 0.9;
    }
    .course-active {
        background-color: #e3f2fd;
        border-left: 4px solid #1976d2;
        color: #0d47a1;
    }
    .course-active strong {
        color: #1565c0;
    }
    .course-passive {
        background-color: #e8f5e9;
        border-left: 4px solid #388e3c;
        color: #1b5e20;
    }
    .course-passive strong {
        color: #2e7d32;
    }
    .mise-liberte {
        background-color: #fff8e1;
        border-left: 4px solid #f57c00;
        color: #e65100;
    }
    .mise-liberte strong {
        color: #ef6c00;
    }
    .conflict-warning {
        background-color: #ffcdd2;
        color: #c62828;
        padding: 10px;
        border-radius: 5px;
        margin: 10px 0;
    }
    .stats-card {
        background-color: #f5f5f5;
        padding: 15px;
        border-radius: 10px;
        text-align: center;
        margin: 10px 0;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    .stats-number {
        font-size: 2.5em;
        font-weight: bold;
        color: #2e7d32;
    }
</style>
""", unsafe_allow_html=True)

# ================================
# FONCTIONS UTILITAIRES AMÉLIORÉES
# ================================

def get_activity_style(activity_type):
    """Retourner la classe CSS selon le type d'activité"""
    styles = {
        'Cours Actif': 'course-active',
        'Cours Passif': 'course-passive',
        'Mise en liberté': 'mise-liberte'
    }
    return styles.get(activity_type, '')

def est_cheval_disponible(cheval, jour, heure_debut, heure_fin, schedule):
    """Vérifier si un cheval est disponible pour un créneau donné"""
    for activite in schedule[cheval][jour]:
        if activite['heure_debut'] < heure_fin and activite['heure_fin'] > heure_debut: 
            return False
    return True

def calculer_duree(heure_debut, heure_fin):
    """Calculer la durée entre deux heures"""
    dummy_date = datetime(2024, 1, 1)
    dt_debut = datetime.combine(dummy_date, heure_debut)
    dt_fin = datetime.combine(dummy_date, heure_fin)
    if dt_fin < dt_debut: 
        dt_fin += timedelta(days=1)
    return (dt_fin - dt_debut).total_seconds() / 3600.0

# ======================================
# NOUVELLES FONCTIONS CORRIGÉES V14.0
# ======================================

def obtenir_occupation_parc_temps_reel_v2(parc_nom, jour, heure_debut, heure_fin, schedule, groupe_en_cours=None):
    """
    Version améliorée qui compte TOUS les chevaux y compris ceux en cours de placement
    pour éviter les double-bookings
    """
    occupation_details = []
    a_un_solo = False
    occupation_totale = 0
    groupes_vus = set()  # Pour éviter de compter plusieurs fois le même groupe
    
    # Parcourir TOUTES les entrées du schedule
    for entite, planning in schedule.items():
        if jour in planning:
            for activite in planning[jour]:
                if (activite['type'] == 'Mise en liberté' and 
                    activite.get('parc') == parc_nom):
                    # Vérifier le chevauchement temporel
                    if (activite['heure_debut'] < heure_fin and 
                        activite['heure_fin'] > heure_debut):
                        
                        if entite.startswith('RESERVED_'):
                            a_un_solo = True
                        else:
                            # Utiliser le groupe_id pour éviter les doubles comptages
                            groupe_id = activite.get('groupe_id')
                            if groupe_id:
                                if groupe_id not in groupes_vus:
                                    groupes_vus.add(groupe_id)
                                    taille = activite.get('taille_groupe', 1)
                                    occupation_totale += taille
                                    occupation_details.append({
                                        'groupe_id': groupe_id,
                                        'taille': taille,
                                        'membres': [entite]  # On pourrait étendre pour lister tous les membres
                                    })
                            else:
                                # Ancien format sans groupe_id (compatibilité)
                                occupation_totale += 1
                                occupation_details.append({
                                    'groupe_id': None,
                                    'taille': 1,
                                    'membres': [entite]
                                })
    
    # Ajouter le groupe en cours de placement si fourni
    if groupe_en_cours:
        occupation_totale += len(groupe_en_cours)
    
    # Si un solo est présent, le parc est complètement bloqué
    if a_un_solo:
        return {'status': 'BLOCKED_SOLO', 'occupation': occupation_totale, 'details': occupation_details}
    
    return {'status': 'AVAILABLE', 'occupation': occupation_totale, 'details': occupation_details}

def determiner_horaire_mise_en_liberte(cours_du_jour):
    """
    Détermine l'horaire de mise en liberté en respectant STRICTEMENT :
    - Matin : 8h00-11h00
    - Après-midi : 12h00-14h30
    """
    PLAGE_MATIN = (time(8, 0), time(11, 0))
    PLAGE_APREM = (time(12, 0), time(14, 30))
    
    # Pas de cours = choix libre entre matin ou après-midi complet
    if not cours_du_jour:
        return [PLAGE_MATIN, PLAGE_APREM]
    
    # Trier les cours par heure de début
    cours_tries = sorted(cours_du_jour, key=lambda x: x['heure_debut'])
    creneaux_possibles = []
    
    # Vérifier si le matin est libre
    premier_cours = cours_tries[0]
    if premier_cours['heure_debut'] >= time(11, 30):  # 30 min de marge après 11h
        creneaux_possibles.append(PLAGE_MATIN)
    elif premier_cours['heure_debut'] > time(9, 0):  # Au moins 1h disponible
        dt_cours = datetime.combine(datetime.min, premier_cours['heure_debut'])
        dt_fin = dt_cours - timedelta(hours=1)
        if dt_fin.time() > time(8, 0):
            creneaux_possibles.append((time(8, 0), dt_fin.time()))
    
    # Vérifier si l'après-midi est libre
    dernier_cours = cours_tries[-1]
    if dernier_cours['heure_fin'] <= time(11, 0):  # Fini avant midi
        creneaux_possibles.append(PLAGE_APREM)
    elif dernier_cours['heure_fin'] < time(13, 30):  # Au moins 1h disponible
        dt_fin_cours = datetime.combine(datetime.min, dernier_cours['heure_fin'])
        dt_debut = dt_fin_cours + timedelta(hours=1)
        if dt_debut.time() < time(14, 30):
            creneaux_possibles.append((dt_debut.time(), time(14, 30)))
    
    return creneaux_possibles

def trouver_groupe_amis_optimal_v2(cheval_principal, amis_dict, liste_chevaux, lieu_dict, 
                                  lieu_cheval, jour, heure_debut, heure_fin, schedule, 
                                  CHEVAUX_SOLOS, parcs_disponibles, chevaux_deja_places):
    """Version améliorée qui forme des groupes optimaux"""
    
    # D'abord, trouver TOUS les amis disponibles
    amis_disponibles = []
    amis_du_cheval = amis_dict.get(cheval_principal, [])
    
    for ami in amis_du_cheval:
        # Ne pas inclure les chevaux solos
        if ami in CHEVAUX_SOLOS:
            continue
            
        if (ami in liste_chevaux and 
            ami not in chevaux_deja_places and
            lieu_dict.get(ami, 'Centre').strip() == lieu_cheval and
            est_cheval_disponible(ami, jour, heure_debut, heure_fin, schedule)):
            
            # Vérifier qu'il n'est pas déjà en mise en liberté
            ami_deja_place = False
            for act in schedule[ami][jour]:
                if (act['type'] == 'Mise en liberté' and 
                    act['heure_debut'] < heure_fin and 
                    act['heure_fin'] > heure_debut):
                    ami_deja_place = True
                    break
            
            if not ami_deja_place:
                amis_disponibles.append(ami)
    
    if not amis_disponibles:
        return []
    
    # Fonction pour vérifier si un groupe est valide (tous amis entre eux)
    def groupe_valide(membres):
        for i, membre1 in enumerate(membres):
            for membre2 in membres[i+1:]:
                # Au moins UN des deux doit avoir l'autre comme ami
                if (membre2 not in amis_dict.get(membre1, []) and 
                    membre1 not in amis_dict.get(membre2, [])):
                    return False
        return True
    
    # Limiter à la capacité maximale des parcs disponibles
    capacite_max = max([p['capacite'] for p in parcs_disponibles], default=2)
    
    # Essayer de former le plus grand groupe possible
    meilleur_groupe = []
    
    for taille in range(min(capacite_max - 1, len(amis_disponibles)), 0, -1):
        for combo in combinations(amis_disponibles, taille):
            groupe_candidat = [cheval_principal] + list(combo)
            if groupe_valide(groupe_candidat):
                meilleur_groupe = groupe_candidat
                break
        if meilleur_groupe:
            break
    
    return meilleur_groupe

# ================================
# FONCTIONS DE VISUALISATION
# ================================

def create_weekly_schedule_html(schedule, type_activite, jours_actifs):
    """Créer un emploi du temps hebdomadaire pour un type d'activité"""
    
    # Définir les paramètres de la grille
    heure_debut_grille = 7
    heure_fin_grille = 19
    intervalle_minutes = 30
    hauteur_cellule = 60
    
    # Créer les créneaux horaires
    creneaux = []
    heure_courante = heure_debut_grille * 60
    heure_fin_minutes = heure_fin_grille * 60
    
    while heure_courante < heure_fin_minutes:
        heures = heure_courante // 60
        minutes = heure_courante % 60
        creneaux.append(f"{heures:02d}:{minutes:02d}")
        heure_courante += intervalle_minutes
    
    # Collecter et grouper toutes les activités par jour et cours
    weekly_grouped_data = {}
    for jour in jours_actifs:
        weekly_grouped_data[jour] = {}
        
        for cheval, planning in schedule.items():
            if cheval.startswith('RESERVED_'):
                continue
                
            if jour in planning:
                for activity in planning[jour]:
                    if activity['type'] == type_activite:
                        cours_key = f"{activity['nom']}_{activity['heure_debut'].strftime('%H:%M')}_{activity['heure_fin'].strftime('%H:%M')}"
                        
                        if cours_key not in weekly_grouped_data[jour]:
                            debut_minutes = activity['heure_debut'].hour * 60 + activity['heure_debut'].minute
                            fin_minutes = activity['heure_fin'].hour * 60 + activity['heure_fin'].minute
                            
                            index_debut = (debut_minutes - heure_debut_grille * 60) // intervalle_minutes
                            nb_creneaux_exact = (fin_minutes - debut_minutes) / intervalle_minutes
                            nb_creneaux = int(nb_creneaux_exact)
                            if nb_creneaux_exact > nb_creneaux:
                                nb_creneaux += 1
                            
                            weekly_grouped_data[jour][cours_key] = {
                                'nom': activity['nom'],
                                'chevaux': [],
                                'index_debut': index_debut,
                                'nb_creneaux': nb_creneaux,
                                'heure_debut': activity['heure_debut'],
                                'heure_fin': activity['heure_fin']
                            }
                        
                        weekly_grouped_data[jour][cours_key]['chevaux'].append(cheval)
    
    # Convertir en liste et assigner des colonnes
    weekly_data = {}
    for jour in jours_actifs:
        weekly_data[jour] = list(weekly_grouped_data[jour].values())
        weekly_data[jour].sort(key=lambda x: x['index_debut'])
        
        # Assigner des colonnes pour éviter les chevauchements
        for activity in weekly_data[jour]:
            activity['colonne'] = 0
            for other in weekly_data[jour]:
                if other == activity:
                    break
                if (other['index_debut'] < activity['index_debut'] + activity['nb_creneaux'] and
                    other['index_debut'] + other['nb_creneaux'] > activity['index_debut'] and
                    other['colonne'] == activity['colonne']):
                    activity['colonne'] += 1
    
    # Trouver le nombre maximum de colonnes nécessaires
    max_colonnes = {}
    for jour in jours_actifs:
        max_col = 0
        if weekly_data[jour]:
            max_col = max(act['colonne'] for act in weekly_data[jour]) + 1
        max_colonnes[jour] = max(1, max_col)
    
    # Créer le HTML
    style_class = get_activity_style(type_activite)
    
    html = '<div class="calendar-container">'
    html += '<table class="calendar-table" style="table-layout: fixed;">'
    
    # En-tête
    html += '<thead><tr>'
    html += '<th class="time-header" style="width: 80px;">Heures</th>'
    for jour in jours_actifs:
        colspan = max_colonnes.get(jour, 1)
        html += f'<th colspan="{colspan}" style="text-align: center; min-width: {180 * colspan}px;">{jour}</th>'
    html += '</tr></thead>'
    
    # Corps
    html += '<tbody>'
    
    cours_affiches = set()
    
    for i, creneau in enumerate(creneaux):
        html += '<tr>'
        html += f'<td class="time-header">{creneau}</td>'
        
        for jour in jours_actifs:
            nb_colonnes = max_colonnes[jour]
            
            for col in range(nb_colonnes):
                html += f'<td style="position: relative; padding: 0; height: {hauteur_cellule}px; border: 1px solid #ddd;">'
                
                for activity in weekly_data[jour]:
                    activity_key = f"{jour}_{activity['nom']}_{activity['index_debut']}_{activity['colonne']}"
                    
                    if activity['index_debut'] == i and activity['colonne'] == col and activity_key not in cours_affiches:
                        cours_affiches.add(activity_key)
                        
                        hauteur = activity['nb_creneaux'] * hauteur_cellule
                        chevaux_tries = sorted(activity['chevaux'])
                        
                        html += f'''
                        <div class="course-block {style_class}" style="
                            position: absolute;
                            top: 0;
                            left: 0;
                            right: 0;
                            height: {hauteur}px;
                            z-index: 10;
                            overflow: auto;
                            display: flex;
                            flex-direction: column;
                            justify-content: flex-start;
                            padding: 6px;
                            margin: 1px;
                        ">
                            <strong style="font-size: 13px; margin-bottom: 2px;">{activity["nom"]}</strong>
                            <small style="font-size: 11px; margin-bottom: 3px;">
                                {activity["heure_debut"].strftime("%H:%M")}-{activity["heure_fin"].strftime("%H:%M")}
                            </small>
                            <small style="font-size: 11px;">
                                <strong>({len(chevaux_tries)} chevaux)</strong><br>
                                {", ".join(chevaux_tries)}
                            </small>
                        </div>
                        '''
                
                html += '</td>'
        
        html += '</tr>'
    
    html += '</tbody></table></div>'
    
    return html

def create_park_weekly_schedule_html_by_lieu(schedule, jours_actifs, lieu_dict, lieu_filtre=None):
    """Version modifiée qui force TOUJOURS la vue liste pour le Centre"""
    
    # Si c'est le Centre, toujours utiliser la vue liste quotidienne
    if lieu_filtre == 'Centre':
        html = '<div style="background-color: #e3f2fd; padding: 10px; border-radius: 5px; margin-bottom: 20px;">'
        html += '<p style="margin: 0; color: #1565c0;">ℹ️ <strong>Centre:</strong> Affichage en vue liste pour une meilleure lisibilité.</p>'
        html += '</div>'
        
        for jour in jours_actifs:
            # Vérifier s'il y a des activités
            has_activities = False
            for cheval, planning in schedule.items():
                if cheval.startswith('RESERVED_'):
                    continue
                if lieu_dict.get(cheval, 'Centre').strip() == 'Centre':
                    if jour in planning:
                        for activity in planning[jour]:
                            if activity['type'] == 'Mise en liberté':
                                has_activities = True
                                break
                if has_activities:
                    break
            
            if has_activities:
                html += create_park_list_view_by_lieu(schedule, jour, lieu_dict, 'Centre')
        
        return html
    
    # Pour les autres lieux, utiliser la logique normale
    all_parcs_utilises = set()
    for jour in jours_actifs:
        for cheval, planning in schedule.items():
            if cheval.startswith('RESERVED_'):
                continue
            if lieu_dict.get(cheval, 'Centre').strip() != lieu_filtre:
                continue
            if jour in planning:
                for activity in planning[jour]:
                    if activity['type'] == 'Mise en liberté':
                        all_parcs_utilises.add(activity.get('parc', 'Parc ?'))
    
    # Si plus de 5 parcs, diviser par jour
    if len(all_parcs_utilises) > 5:
        return create_park_daily_schedules_html_by_lieu(schedule, jours_actifs, lieu_dict, lieu_filtre)
    
    # Sinon, utiliser l'affichage hebdomadaire normal
    return create_park_weekly_schedule_html_normal(schedule, jours_actifs, lieu_dict, lieu_filtre)

def create_park_weekly_schedule_html_normal(schedule, jours_actifs, lieu_dict, lieu_filtre=None):
    """Version normale du calendrier hebdomadaire (pour peu de parcs)"""
    
    # Définir les paramètres de la grille
    heure_debut_grille = 7
    heure_fin_grille = 17
    intervalle_minutes = 30
    hauteur_cellule = 70
    
    # Créer les créneaux horaires
    creneaux = []
    heure_courante = heure_debut_grille * 60
    heure_fin_minutes = heure_fin_grille * 60
    
    while heure_courante < heure_fin_minutes:
        heures = heure_courante // 60
        minutes = heure_courante % 60
        creneaux.append(f"{heures:02d}:{minutes:02d}")
        heure_courante += intervalle_minutes
    
    # Collecter toutes les mises en liberté
    weekly_data = {}
    parcs_utilises_par_jour = {}
    
    for jour in jours_actifs:
        weekly_data[jour] = []
        parcs_utilises_par_jour[jour] = set()
        
        for cheval, planning in schedule.items():
            if cheval.startswith('RESERVED_'):
                continue
                
            if lieu_filtre and lieu_dict.get(cheval, 'Centre').strip() != lieu_filtre:
                continue
                
            if jour in planning:
                for activity in planning[jour]:
                    if activity['type'] == 'Mise en liberté':
                        heure_debut = activity['heure_debut']
                        heure_fin = activity['heure_fin']
                        parc = activity.get('parc', 'Parc ?')
                        
                        parcs_utilises_par_jour[jour].add(parc)
                        
                        debut_minutes = heure_debut.hour * 60 + heure_debut.minute
                        fin_minutes = heure_fin.hour * 60 + heure_fin.minute
                        
                        index_debut = (debut_minutes - heure_debut_grille * 60) // intervalle_minutes
                        
                        nb_creneaux_exact = (fin_minutes - debut_minutes) / intervalle_minutes
                        nb_creneaux = int(nb_creneaux_exact)
                        if nb_creneaux_exact > nb_creneaux:
                            nb_creneaux += 1
                        
                        weekly_data[jour].append({
                            'parc': parc,
                            'cheval': cheval,
                            'index_debut': index_debut,
                            'nb_creneaux': nb_creneaux,
                            'heure_debut': heure_debut,
                            'heure_fin': heure_fin
                        })
    
    # Grouper les activités
    weekly_grouped = {}
    
    for jour in jours_actifs:
        weekly_grouped[jour] = {}
        for activity in weekly_data[jour]:
            key = f"{activity['parc']}_{activity['index_debut']}_{activity['nb_creneaux']}"
            if key not in weekly_grouped[jour]:
                weekly_grouped[jour][key] = {
                    'parc': activity['parc'],
                    'chevaux': [],
                    'index_debut': activity['index_debut'],
                    'nb_creneaux': activity['nb_creneaux'],
                    'heure_debut': activity['heure_debut'],
                    'heure_fin': activity['heure_fin']
                }
            weekly_grouped[jour][key]['chevaux'].append(activity['cheval'])
    
    all_parcs_utilises = set()
    for jour_parcs in parcs_utilises_par_jour.values():
        all_parcs_utilises.update(jour_parcs)
    
    if not all_parcs_utilises:
        return f'<div style="padding: 20px; text-align: center; color: #666;">Aucune mise en liberté planifiée pour ce lieu</div>'
    
    parcs_liste = sorted(list(all_parcs_utilises))
    
    # Créer le HTML
    html = '<div class="calendar-container">'
    html += '<table class="calendar-table" style="table-layout: fixed;">'
    
    # En-tête
    html += '<thead><tr>'
    html += '<th class="time-header" style="width: 80px;">Heures</th>'
    
    for jour in jours_actifs:
        nb_parcs_jour = len(parcs_utilises_par_jour[jour])
        if nb_parcs_jour == 0:
            nb_parcs_jour = 1
        largeur_min = max(150, 200)
        html += f'<th colspan="{nb_parcs_jour}" style="text-align: center; min-width: {largeur_min * nb_parcs_jour}px;">{jour}</th>'
    html += '</tr>'
    
    # Sous-en-tête avec les noms des parcs
    html += '<tr>'
    html += '<th class="time-header"></th>'
    for jour in jours_actifs:
        parcs_du_jour = sorted(list(parcs_utilises_par_jour[jour]))
        if not parcs_du_jour:
            html += '<th style="font-size: 11px; padding: 5px;">-</th>'
        else:
            for parc in parcs_du_jour:
                html += f'<th style="font-size: 11px; padding: 5px;">{parc}</th>'
    html += '</tr></thead>'
    
    # Corps
    html += '<tbody>'
    
    activites_affichees = set()
    
    for i, creneau in enumerate(creneaux):
        html += '<tr>'
        html += f'<td class="time-header">{creneau}</td>'
        
        for jour in jours_actifs:
            parcs_du_jour = sorted(list(parcs_utilises_par_jour[jour]))
            if not parcs_du_jour:
                html += f'<td style="position: relative; padding: 0; height: {hauteur_cellule}px; border: 1px solid #ddd;"></td>'
            else:
                for parc in parcs_du_jour:
                    html += f'<td style="position: relative; padding: 0; height: {hauteur_cellule}px; border: 1px solid #ddd;">'
                    
                    for key, activity in weekly_grouped[jour].items():
                        if activity['parc'] == parc and activity['index_debut'] == i:
                            activity_key = f"{jour}_{key}"
                            
                            if activity_key not in activites_affichees:
                                activites_affichees.add(activity_key)
                                
                                hauteur = activity['nb_creneaux'] * hauteur_cellule
                                chevaux_tries = sorted(activity['chevaux'])
                                chevaux_reels = [ch for ch in chevaux_tries if not ch.endswith('_reserved')]
                                
                                html += f'''
                                <div class="course-block mise-liberte" style="
                                    position: absolute;
                                    top: 0;
                                    left: 0;
                                    right: 0;
                                    height: {hauteur}px;
                                    z-index: 10;
                                    overflow: auto;
                                    display: flex;
                                    flex-direction: column;
                                    justify-content: flex-start;
                                    padding: 6px;
                                    margin: 1px;
                                ">
                                    <small style="font-size: 11px; margin-bottom: 3px;">
                                        {activity["heure_debut"].strftime("%H:%M")}-{activity["heure_fin"].strftime("%H:%M")}
                                    </small>
                                    <small style="font-size: 11px;">
                                        <strong>({len(chevaux_reels)} chevaux)</strong><br>
                                        {", ".join(chevaux_reels)}
                                    </small>
                                </div>
                                '''
                    
                    html += '</td>'
        
        html += '</tr>'
    
    html += '</tbody></table></div>'
    
    return html

def create_park_daily_schedules_html_by_lieu(schedule, jours_actifs, lieu_dict, lieu_filtre=None):
    """Créer des tableaux séparés par jour quand il y a trop de parcs"""
    
    html = f'<div style="background-color: #fff3e0; padding: 10px; border-radius: 5px; margin-bottom: 20px;">'
    html += f'<p style="margin: 0; color: #e65100;">⚠️ <strong>Note:</strong> {lieu_filtre} a beaucoup de parcs. L\'affichage est divisé par jour pour une meilleure lisibilité.</p>'
    html += '</div>'
    
    # Définir les paramètres de la grille
    heure_debut_grille = 7
    heure_fin_grille = 17
    intervalle_minutes = 30
    hauteur_cellule = 60
    
    # Créer les créneaux horaires
    creneaux = []
    heure_courante = heure_debut_grille * 60
    heure_fin_minutes = heure_fin_grille * 60
    
    while heure_courante < heure_fin_minutes:
        heures = heure_courante // 60
        minutes = heure_courante % 60
        creneaux.append(f"{heures:02d}:{minutes:02d}")
        heure_courante += intervalle_minutes
    
    # Créer un tableau pour chaque jour
    for jour in jours_actifs:
        # Collecter les données pour ce jour
        jour_data = []
        parcs_utilises = set()
        
        for cheval, planning in schedule.items():
            if cheval.startswith('RESERVED_'):
                continue
            if lieu_filtre and lieu_dict.get(cheval, 'Centre').strip() != lieu_filtre:
                continue
                
            if jour in planning:
                for activity in planning[jour]:
                    if activity['type'] == 'Mise en liberté':
                        heure_debut = activity['heure_debut']
                        heure_fin = activity['heure_fin']
                        parc = activity.get('parc', 'Parc ?')
                        
                        parcs_utilises.add(parc)
                        
                        debut_minutes = heure_debut.hour * 60 + heure_debut.minute
                        fin_minutes = heure_fin.hour * 60 + heure_fin.minute
                        
                        index_debut = (debut_minutes - heure_debut_grille * 60) // intervalle_minutes
                        
                        nb_creneaux_exact = (fin_minutes - debut_minutes) / intervalle_minutes
                        nb_creneaux = int(nb_creneaux_exact)
                        if nb_creneaux_exact > nb_creneaux:
                            nb_creneaux += 1
                        
                        jour_data.append({
                            'parc': parc,
                            'cheval': cheval,
                            'index_debut': index_debut,
                            'nb_creneaux': nb_creneaux,
                            'heure_debut': heure_debut,
                            'heure_fin': heure_fin
                        })
        
        if not parcs_utilises:
            continue
        
        # Grouper les activités
        jour_grouped = {}
        for activity in jour_data:
            key = f"{activity['parc']}_{activity['index_debut']}_{activity['nb_creneaux']}"
            if key not in jour_grouped:
                jour_grouped[key] = {
                    'parc': activity['parc'],
                    'chevaux': [],
                    'index_debut': activity['index_debut'],
                    'nb_creneaux': activity['nb_creneaux'],
                    'heure_debut': activity['heure_debut'],
                    'heure_fin': activity['heure_fin']
                }
            jour_grouped[key]['chevaux'].append(activity['cheval'])
        
        # Créer le tableau pour ce jour
        html += f'<div style="margin-bottom: 30px;">'
        html += f'<h5 style="color: #2e7d32; margin-bottom: 10px;">📅 {jour}</h5>'
        html += '<div class="calendar-container">'
        html += '<table class="calendar-table" style="table-layout: fixed;">'
        
        # En-tête
        html += '<thead><tr>'
        html += '<th class="time-header" style="width: 80px;">Heures</th>'
        
        parcs_liste = sorted(list(parcs_utilises))
        for parc in parcs_liste:
            html += f'<th style="min-width: 180px; font-size: 12px;">{parc}</th>'
        html += '</tr></thead>'
        
        # Corps
        html += '<tbody>'
        
        activites_affichees = set()
        
        for i, creneau in enumerate(creneaux):
            html += '<tr>'
            html += f'<td class="time-header">{creneau}</td>'
            
            for parc in parcs_liste:
                html += f'<td style="position: relative; padding: 0; height: {hauteur_cellule}px; border: 1px solid #ddd;">'
                
                for key, activity in jour_grouped.items():
                    if activity['parc'] == parc and activity['index_debut'] == i:
                        activity_key = f"{jour}_{key}"
                        
                        if activity_key not in activites_affichees:
                            activites_affichees.add(activity_key)
                            
                            hauteur = activity['nb_creneaux'] * hauteur_cellule
                            chevaux_tries = sorted(activity['chevaux'])
                            chevaux_reels = [ch for ch in chevaux_tries if not ch.endswith('_reserved')]
                            
                            if len(chevaux_reels) == 1:
                                border_color = "#ff9800"
                            else:
                                border_color = "#4caf50"
                            
                            html += f'''
                            <div class="course-block mise-liberte" style="
                                position: absolute;
                                top: 0;
                                left: 0;
                                right: 0;
                                height: {hauteur}px;
                                z-index: 10;
                                overflow: auto;
                                display: flex;
                                flex-direction: column;
                                justify-content: flex-start;
                                padding: 6px;
                                margin: 1px;
                                border-left: 4px solid {border_color};
                            ">
                                <small style="font-size: 10px; font-weight: bold; margin-bottom: 2px;">
                                    {activity["heure_debut"].strftime("%H:%M")}-{activity["heure_fin"].strftime("%H:%M")}
                                </small>
                                <small style="font-size: 10px;">
                                    {", ".join(chevaux_reels[:3])}{"..." if len(chevaux_reels) > 3 else ""}
                                    <br>({len(chevaux_reels)} ch.)
                                </small>
                            </div>
                            '''
                
                html += '</td>'
            
            html += '</tr>'
        
        html += '</tbody></table></div></div>'
    
    return html

def create_park_list_view_by_lieu(schedule, jour, lieu_dict, lieu_filtre):
    """Créer une vue en liste des mises en liberté pour un jour et un lieu spécifiques"""
    
    # Collecter toutes les mises en liberté
    parcs_data = {}
    
    for cheval, planning in schedule.items():
        if cheval.startswith('RESERVED_'):
            continue
            
        if lieu_dict.get(cheval, 'Centre').strip() != lieu_filtre:
            continue
            
        if jour in planning:
            for activity in planning[jour]:
                if activity['type'] == 'Mise en liberté':
                    parc = activity.get('parc', 'Parc ?')
                    heure_debut = activity['heure_debut']
                    heure_fin = activity['heure_fin']
                    
                    creneau_key = f"{heure_debut.strftime('%H:%M')}-{heure_fin.strftime('%H:%M')}"
                    
                    if parc not in parcs_data:
                        parcs_data[parc] = {}
                    
                    if creneau_key not in parcs_data[parc]:
                        parcs_data[parc][creneau_key] = {
                            'heure_debut': heure_debut,
                            'heure_fin': heure_fin,
                            'chevaux': []
                        }
                    
                    parcs_data[parc][creneau_key]['chevaux'].append(cheval)
    
    if not parcs_data:
        return f'<div style="padding: 20px; text-align: center; color: #666;">Aucune mise en liberté planifiée pour {lieu_filtre} le {jour}</div>'
    
    # Créer le HTML en format liste
    html = f'<div style="background-color: #f9f9f9; padding: 20px; border-radius: 10px; margin: 10px 0;">'
    html += f'<h4 style="color: #2e7d32; margin-bottom: 15px;">📍 {lieu_filtre} - {jour}</h4>'
    
    # Trier les parcs
    for parc in sorted(parcs_data.keys()):
        html += f'<div style="background-color: white; border-left: 4px solid #f57c00; padding: 15px; margin-bottom: 15px; border-radius: 5px; box-shadow: 0 2px 4px rgba(0,0,0,0.1);">'
        html += f'<h5 style="color: #ef6c00; margin: 0 0 10px 0; font-size: 16px;">🏞️ {parc}</h5>'
        
        creneaux_tries = sorted(parcs_data[parc].items(), 
                               key=lambda x: x[1]['heure_debut'])
        
        for creneau_key, creneau_data in creneaux_tries:
            chevaux = sorted(creneau_data['chevaux'])
            chevaux_reels = [ch for ch in chevaux if not ch.endswith('_reserved')]
            
            if len(chevaux_reels) == 1:
                type_sortie = "Solo"
                style_badge = "background-color: #ff9800; color: white;"
            else:
                type_sortie = f"Groupe ({len(chevaux_reels)})"
                style_badge = "background-color: #4caf50; color: white;"
            
            html += f'<div style="margin-bottom: 10px; padding: 10px; background-color: #fafafa; border-radius: 5px;">'
            html += f'<div style="display: flex; align-items: center; margin-bottom: 5px;">'
            html += f'<span style="font-weight: bold; color: #333; margin-right: 10px;">⏰ {creneau_key}</span>'
            html += f'<span style="padding: 3px 8px; border-radius: 3px; font-size: 12px; {style_badge}">{type_sortie}</span>'
            html += f'</div>'
            html += f'<div style="color: #666; font-size: 14px; margin-left: 20px;">'
            
            if len(chevaux_reels) == 1:
                html += f'🐴 {chevaux_reels[0]}'
            else:
                html += f'🐴 {", ".join(chevaux_reels)}'
            
            html += f'</div>'
            html += f'</div>'
        
        html += f'</div>'
    
    html += f'</div>'
    
    return html

def afficher_tableau_statistiques(df_report):
    """Affiche le tableau des statistiques d'utilisation dans l'app"""
    st.markdown("### 📊 Tableau d'utilisation des chevaux")
    
    # Fonction pour colorier les lignes avec dépassement
    def highlight_depassement(row):
        if "Oui" in str(row['Dépassement']):
            return ['background-color: #ffcdd2'] * len(row)
        return [''] * len(row)
    
    # Afficher le DataFrame stylé
    st.dataframe(
        df_report.style.apply(highlight_depassement, axis=1),
        use_container_width=True,
        height=400
    )
    
    # Statistiques résumées
    col1, col2, col3 = st.columns(3)
    
    with col1:
        nb_depassements = len(df_report[df_report['Dépassement'].str.contains('Oui', na=False)])
        st.metric("Chevaux en dépassement", nb_depassements)
    
    with col2:
        heures_actives_moy = df_report['Heures Actives'].str.replace(',', '.').astype(float).mean()
        st.metric("Heures actives moyennes", f"{heures_actives_moy:.1f}h")
    
    with col3:
        heures_passives_moy = df_report['Heures Passives'].str.replace(',', '.').astype(float).mean()
        st.metric("Heures passives moyennes", f"{heures_passives_moy:.1f}h")

# ================================
# INTERFACE PRINCIPALE
# ================================

# En-tête principal
st.markdown("""
<div style='text-align: center; padding: 20px; background: linear-gradient(135deg, #2e7d32 0%, #66bb6a 100%); 
            color: white; border-radius: 10px; margin-bottom: 30px;'>
    <h1 style='margin: 0;'>🐴 Planificateur d'Horaires Équestres</h1>
    <p style='margin: 10px 0 0 0; opacity: 0.9;'>Version 14.0 - Double-booking corrigé + Optimisation avancée</p>
</div>
""", unsafe_allow_html=True)

# Initialiser l'état
if 'schedule' not in st.session_state:
    st.session_state.schedule = None
if 'horaires_generes' not in st.session_state:
    st.session_state.horaires_generes = False

# Barre latérale pour la configuration
with st.sidebar:
    st.header("⚙️ Configuration")
    
    st.subheader("🐎 Chevaux solos")
    chevaux_solos_text = st.text_area(
        "Un cheval par ligne:",
        value="Mykola\nManhattan\nBully",
        height=100
    )
    CHEVAUX_SOLOS = [c.strip() for c in chevaux_solos_text.split('\n') if c.strip()]
    
    st.subheader("📅 Jours actifs")
    JOURS_SEMAINE = st.multiselect(
        "Sélectionner les jours:",
        ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche'],
        default=['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi']
    )

# Onglets principaux
tab1, tab2, tab3, tab4 = st.tabs([
    "📁 Import des données", 
    "🔄 Génération", 
    "📊 Visualisation des horaires", 
    "📥 Export"
])

# TAB 1: Import
with tab1:
    st.header("Import des fichiers CSV")
    
    with st.expander("📖 Instructions", expanded=True):
        st.info("""
        **Fichiers requis:**
        1. **BD_chevaux.csv** - Liste des chevaux avec leur lieu
        2. **BD_competences_chevaux.csv** - Compétences
        3. **BD_cours_manège.csv** - Cours actifs
        4. **BD_cours_autres.csv** - Cours passifs
        5. **BD_amis_long.csv** - Relations d'amitié
        6. **BD_parcs.csv** - Configuration des parcs par lieu
        
        **⚠️ Règles importantes V14.0:**
        - Maximum 2 cours actifs par cheval par jour
        - Les chevaux solos ne peuvent JAMAIS être placés avec d'autres
        - Chaque cheval doit avoir au minimum 1h de mise en liberté par jour
        - Horaires stricts : 8h-11h (matin) et 12h-14h30 (après-midi)
        - **NOUVEAU:** Système anti double-booking des parcs
        - **NOUVEAU:** Optimisation intelligente de l'utilisation des espaces
        """)
    
    col1, col2 = st.columns(2)
    
    with col1:
        file_chevaux = st.file_uploader("BD_chevaux.csv", type=['csv'], key='chevaux')
        file_competences = st.file_uploader("BD_competences_chevaux.csv", type=['csv'], key='competences')
        file_amis = st.file_uploader("BD_amis_long.csv", type=['csv'], key='amis')
    
    with col2:
        file_cours_manege = st.file_uploader("BD_cours_manège.csv", type=['csv'], key='manege')
        file_cours_autres = st.file_uploader("BD_cours_autres.csv", type=['csv'], key='autres')
        file_parcs = st.file_uploader("BD_parcs.csv", type=['csv'], key='parcs')
    
    all_files_uploaded = all([file_chevaux, file_competences, file_cours_manege, file_cours_autres, file_amis, file_parcs])
    
    if all_files_uploaded:
        st.success("✅ Tous les fichiers ont été chargés!")

# TAB 2: Génération avec système amélioré
with tab2:
    st.header("Génération des horaires")
    
    if not all_files_uploaded:
        st.error("❌ Veuillez d'abord charger tous les fichiers dans l'onglet 'Import des données'")
    else:
        if st.button("🚀 Générer les horaires", type="primary", use_container_width=True):
            with st.spinner("Génération en cours... Cela peut prendre quelques secondes."):
                try:
                    # CHARGEMENT ET PRÉPARATION DES DONNÉES
                    df_chevaux = pd.read_csv(file_chevaux, sep=';')
                    df_competences = pd.read_csv(file_competences, sep=';')
                    df_cours_manege = pd.read_csv(file_cours_manege, sep=';')
                    df_cours_autres = pd.read_csv(file_cours_autres, sep=';')
                    df_amis = pd.read_csv(file_amis, sep=';')
                    df_parcs = pd.read_csv(file_parcs, sep=';')
                    
                    # Nettoyage des espaces
                    df_chevaux['Nom_Cheval'] = df_chevaux['Nom_Cheval'].str.strip()
                    df_competences['Nom_Cheval'] = df_competences['Nom_Cheval'].str.strip()
                    df_amis['Nom_Cheval'] = df_amis['Nom_Cheval'].str.strip()
                    df_amis['Amis'] = df_amis['Amis'].str.strip()
                    df_parcs['Lieu'] = df_parcs['Lieu'].str.strip()
                    df_parcs['Nom_Parc'] = df_parcs['Nom_Parc'].str.strip()
                    
                    # Traitement des heures
                    for df in [df_cours_manege, df_cours_autres]:
                        df.dropna(subset=['Heure_début', 'Heure_fin'], inplace=True)
                        df['Heure_début'] = pd.to_datetime(df['Heure_début'], format='%H:%M', errors='coerce').dt.time
                        df['Heure_fin'] = pd.to_datetime(df['Heure_fin'], format='%H:%M', errors='coerce').dt.time
                    
                    # Créer les dictionnaires
                    df_cours_manege['Cours_nom_norm'] = df_cours_manege['Cours_nom'].str.lower()
                    competences_dict = {cheval.strip(): {} for cheval in df_chevaux['Nom_Cheval']}
                    for _, row in df_competences.iterrows(): 
                        competences_dict[row['Nom_Cheval']][row['Competence']] = row['Qualification']
                    
                    amis_dict = {cheval.strip(): [] for cheval in df_chevaux['Nom_Cheval']}
                    for _, row in df_amis.iterrows():
                        if pd.notna(row['Amis']): 
                            amis_dict[row['Nom_Cheval']].append(row['Amis'])
                    
                    # Créer dictionnaire des lieux par cheval
                    lieu_dict = {}
                    for _, row in df_chevaux.iterrows():
                        lieu_dict[row['Nom_Cheval']] = row.get('Lieu', 'Centre')
                    
                    # Créer dictionnaire des parcs par lieu
                    parcs_par_lieu = {}
                    for _, row in df_parcs.iterrows():
                        lieu = row['Lieu']
                        if lieu not in parcs_par_lieu:
                            parcs_par_lieu[lieu] = []
                        parcs_par_lieu[lieu].append({
                            'nom': row['Nom_Parc'],
                            'capacite': int(row['Capacite_Max'])
                        })
                    
                    liste_chevaux = df_chevaux['Nom_Cheval'].tolist()
                    work_hours = {cheval: {'active': 0.0, 'passive': 0.0} for cheval in liste_chevaux}
                    schedule = {cheval: {jour: [] for jour in JOURS_SEMAINE} for cheval in liste_chevaux}
                    conflits_temporaires = []
                    
                    # Progress bar
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    
                    # PLANIFICATION (1/3): Cours Actifs
                    status_text.text("Planification des cours actifs...")
                    progress_bar.progress(20)
                    
                    # Compteur de cours actifs par cheval et par jour
                    cours_actifs_par_jour = {cheval: {jour: 0 for jour in JOURS_SEMAINE} for cheval in liste_chevaux}
                    cours_non_assignes = []
                    
                    df_cours_manege_tries = df_cours_manege.sort_values(by=['Jour', 'Heure_début'])
                    for _, cours in df_cours_manege_tries.iterrows():
                        jour, hd, hf, comp, requis = cours['Jour'], cours['Heure_début'], cours['Heure_fin'], cours['Exigence_1'], cours['Nombre_chevaux']
                        if not all([isinstance(c, str) for c in [jour, comp]]) or pd.isna(requis): continue
                        if jour not in JOURS_SEMAINE: continue
                        
                        # Filtrer les candidats qui ont moins de 2 cours actifs ce jour
                        candidats = []
                        for nom in liste_chevaux:
                            max_heures = df_chevaux.loc[df_chevaux['Nom_Cheval'] == nom, 'Max_heures_Travail'].iloc[0]
                            if (max_heures > 0 and 
                                est_cheval_disponible(nom, jour, hd, hf, schedule) and
                                cours_actifs_par_jour[nom][jour] < 2):
                                qualif = competences_dict.get(nom, {}).get(comp, 'Non')
                                if qualif in ['Oui', 'Dépannage']:
                                    candidats.append({'nom': nom, 'qualif': qualif})
                        
                        candidats.sort(key=lambda c: (0 if c['qualif'] == 'Oui' else 1, work_hours[c['nom']]['active']))
                        selection = candidats[:int(requis)]
                        
                        if len(selection) < int(requis):
                            manquants = int(requis) - len(selection)
                            cours_non_assignes.append(f"{cours['Cours_nom']} le {jour} {hd.strftime('%H:%M')} - Manque {manquants} cheval(x)")
                        
                        duree = calculer_duree(hd, hf)
                        
                        for cheval in selection:
                            activite = {'type': 'Cours Actif', 'nom': cours['Cours_nom'], 'nom_norm': cours['Cours_nom_norm'], 'heure_debut': hd, 'heure_fin': hf}
                            schedule[cheval['nom']][jour].append(activite)
                            work_hours[cheval['nom']]['active'] += duree
                            cours_actifs_par_jour[cheval['nom']][jour] += 1
                    
                    # PLANIFICATION (2/3): Mises en Liberté avec SYSTÈME ANTI DOUBLE-BOOKING
                    status_text.text("Planification des mises en liberté (système anti double-booking)...")
                    progress_bar.progress(60)
                    
                    for jour in JOURS_SEMAINE:
                        chevaux_deja_places = []
                        
                        # Fonction pour compter les amis non-solos
                        def compter_amis(cheval):
                            return len([ami for ami in amis_dict.get(cheval, []) if ami not in CHEVAUX_SOLOS])
                        
                        def compter_cours_du_jour(cheval):
                            return len([act for act in schedule[cheval][jour] if act['type'] == 'Cours Actif'])
                        
                        # PLANIFICATION EN 2 PASSES
                        chevaux_contraints = []
                        chevaux_libres = []
                        
                        for cheval in liste_chevaux:
                            nb_cours = compter_cours_du_jour(cheval)
                            if cheval in CHEVAUX_SOLOS or nb_cours > 0:
                                chevaux_contraints.append(cheval)
                            else:
                                chevaux_libres.append(cheval)
                        
                        # Trier les chevaux contraints : solos d'abord, puis par nombre de cours
                        chevaux_contraints.sort(key=lambda x: (
                            x not in CHEVAUX_SOLOS,  # Solos d'abord
                            -compter_cours_du_jour(x),  # Plus de cours ensuite
                            x  # Ordre alphabétique
                        ))
                        
                        # Trier les chevaux libres par nombre d'amis (pour favoriser les groupes)
                        chevaux_libres.sort(key=lambda x: (-compter_amis(x), x))
                        
                        # Combiner les deux listes
                        chevaux_tries = chevaux_contraints + chevaux_libres
                        
                        # Pour chaque cheval, déterminer sa mise en liberté
                        for cheval_nom in chevaux_tries:
                            if cheval_nom in chevaux_deja_places:
                                continue
                                
                            lieu_cheval = lieu_dict.get(cheval_nom, 'Centre').strip()
                            
                            if lieu_cheval not in parcs_par_lieu:
                                conflits_temporaires.append(f"Lieu '{lieu_cheval}' non trouvé dans BD_parcs pour {cheval_nom}")
                                continue
                            
                            cours_du_jour = [act for act in schedule[cheval_nom][jour] if act['type'] == 'Cours Actif']
                            creneaux_possibles = determiner_horaire_mise_en_liberte(cours_du_jour)
                            
                            # Filtrer les créneaux trop courts
                            creneaux_valides = []
                            for debut, fin in creneaux_possibles:
                                duree = calculer_duree(debut, fin)
                                if duree >= 1.0:  # Minimum 1h
                                    creneaux_valides.append((debut, fin, duree))
                            
                            est_cheval_libre = cheval_nom not in CHEVAUX_SOLOS and len(cours_du_jour) == 0
                            
                            if creneaux_valides:
                                # Trier par durée décroissante
                                creneaux_valides.sort(key=lambda x: x[2], reverse=True)
                                
                                heure_debut_liberte = None
                                heure_fin_liberte = None
                                
                                # Pour les chevaux libres, préférer l'après-midi COMPLET
                                if est_cheval_libre:
                                    for debut, fin, duree in creneaux_valides:
                                        if debut >= time(12, 0) and duree >= 2.5:
                                            heure_debut_liberte = debut
                                            heure_fin_liberte = fin
                                            break
                                    
                                    if not heure_debut_liberte:
                                        debut, fin, duree = creneaux_valides[0]
                                        heure_debut_liberte = debut
                                        heure_fin_liberte = fin
                                else:
                                    debut, fin, duree = creneaux_valides[0]
                                    heure_debut_liberte = debut
                                    heure_fin_liberte = fin
                                
                                if not heure_debut_liberte:
                                    conflits_temporaires.append(f"Aucun créneau valide pour {cheval_nom} le {jour}")
                                    continue
                                
                                # Trouver un parc disponible avec le NOUVEAU SYSTÈME
                                parcs_disponibles = parcs_par_lieu.get(lieu_cheval, [])
                                parc_assigne = None
                                groupe_final = []
                                
                                # Traiter les chevaux solos
                                if cheval_nom in CHEVAUX_SOLOS:
                                    # Priorité aux Round Pen pour les solos
                                    round_pens = [p for p in parcs_disponibles if 'Round Pen' in p['nom']]
                                    autres_parcs = [p for p in parcs_disponibles if 'Round Pen' not in p['nom']]
                                    
                                    # D'abord essayer les Round Pen
                                    for parc in round_pens:
                                        result = obtenir_occupation_parc_temps_reel_v2(
                                            parc['nom'], jour, heure_debut_liberte, heure_fin_liberte, schedule
                                        )
                                        
                                        if result['occupation'] == 0:
                                            parc_assigne = parc['nom']
                                            break
                                    
                                    # Si pas de Round Pen libre, essayer les autres parcs
                                    if not parc_assigne:
                                        for parc in autres_parcs:
                                            result = obtenir_occupation_parc_temps_reel_v2(
                                                parc['nom'], jour, heure_debut_liberte, heure_fin_liberte, schedule
                                            )
                                            
                                            if result['occupation'] == 0:
                                                parc_assigne = parc['nom']
                                                break
                                else:
                                    # Pour les chevaux non-solos
                                    # D'abord essayer de former le plus grand groupe possible
                                    groupe_optimal = trouver_groupe_amis_optimal_v2(
                                        cheval_nom, amis_dict, liste_chevaux, lieu_dict, 
                                        lieu_cheval, jour, heure_debut_liberte, heure_fin_liberte, 
                                        schedule, CHEVAUX_SOLOS, parcs_disponibles, chevaux_deja_places
                                    )
                                    
                                    if groupe_optimal and len(groupe_optimal) > 1:
                                        taille_groupe = len(groupe_optimal)
                                        
                                        # Chercher le meilleur parc pour ce groupe
                                        parcs_candidats = []
                                        
                                        for parc in parcs_disponibles:
                                            result = obtenir_occupation_parc_temps_reel_v2(
                                                parc['nom'], jour, heure_debut_liberte, heure_fin_liberte, 
                                                schedule, groupe_optimal
                                            )
                                            
                                            if result['status'] == 'BLOCKED_SOLO':
                                                continue
                                            
                                            places_libres = parc['capacite'] - result['occupation']
                                            
                                            if places_libres >= 0:
                                                # Pour les chevaux libres, accepter tous les parcs
                                                if est_cheval_libre or 'Round Pen' not in parc['nom']:
                                                    if places_libres == 0:
                                                        # Capacité parfaite
                                                        parcs_candidats.append((parc, 0, result['occupation']))
                                                    else:
                                                        # Capacité suffisante
                                                        difference = places_libres
                                                        parcs_candidats.append((parc, difference, result['occupation']))
                                        
                                        # Trier par priorité
                                        parcs_candidats.sort(key=lambda x: (x[1], x[2]))
                                        
                                        # Préférer Randonné pour les groupes si libre
                                        for parc, prio, occ in parcs_candidats:
                                            if 'Randonné' in parc['nom'] and occ == 0:
                                                parc_assigne = parc['nom']
                                                groupe_final = groupe_optimal
                                                break
                                        
                                        # Sinon prendre le meilleur candidat
                                        if not parc_assigne and parcs_candidats:
                                            parc_assigne = parcs_candidats[0][0]['nom']
                                            groupe_final = groupe_optimal
                                    
                                    # Si pas de groupe ou pas de parc pour groupe, placer seul
                                    if not parc_assigne:
                                        # Chercher un parc pour un cheval seul
                                        parcs_tries_solo = []
                                        
                                        for parc in parcs_disponibles:
                                            result = obtenir_occupation_parc_temps_reel_v2(
                                                parc['nom'], jour, heure_debut_liberte, heure_fin_liberte, 
                                                schedule, [cheval_nom]
                                            )
                                            
                                            if result['status'] == 'BLOCKED_SOLO':
                                                continue
                                            
                                            if result['occupation'] <= parc['capacite']:
                                                if est_cheval_libre:
                                                    priorite = 0 if result['occupation'] > 0 else 1
                                                    parcs_tries_solo.append((parc, priorite, result['occupation']))
                                                elif 'Round Pen' not in parc['nom'] and 'Randonné' not in parc['nom']:
                                                    priorite = 0 if result['occupation'] > 0 else 1
                                                    parcs_tries_solo.append((parc, priorite, result['occupation']))
                                        
                                        parcs_tries_solo.sort(key=lambda x: (x[1], -x[2]))
                                        
                                        if parcs_tries_solo:
                                            parc_assigne = parcs_tries_solo[0][0]['nom']
                                        else:
                                            if est_cheval_libre:
                                                for parc in parcs_disponibles:
                                                    result = obtenir_occupation_parc_temps_reel_v2(
                                                        parc['nom'], jour, heure_debut_liberte, heure_fin_liberte, 
                                                        schedule, [cheval_nom]
                                                    )
                                                    if result['status'] != 'BLOCKED_SOLO' and result['occupation'] <= parc['capacite']:
                                                        parc_assigne = parc['nom']
                                                        break
                                
                                # Si on a trouvé un parc - PLACEMENT ATOMIQUE
                                if parc_assigne:
                                    # Générer un ID unique pour le groupe
                                    groupe_id = f"{jour}_{parc_assigne}_{heure_debut_liberte}_{datetime.now().timestamp()}"
                                    
                                    if groupe_final:
                                        # Placer TOUT le groupe IMMÉDIATEMENT
                                        for membre in groupe_final:
                                            autres = [m for m in groupe_final if m != membre]
                                            details_membre = f"avec {', '.join(autres)}, {parc_assigne}"
                                            
                                            activite_liberte = {
                                                'type': 'Mise en liberté',
                                                'nom': details_membre,
                                                'parc': parc_assigne,
                                                'heure_debut': heure_debut_liberte,
                                                'heure_fin': heure_fin_liberte,
                                                'groupe_id': groupe_id,
                                                'taille_groupe': len(groupe_final)
                                            }
                                            
                                            schedule[membre][jour].append(activite_liberte)
                                            chevaux_deja_places.append(membre)
                                    else:
                                        # Placer seul
                                        details = f"Sortie seul, {parc_assigne}"
                                        
                                        activite_liberte = {
                                            'type': 'Mise en liberté',
                                            'nom': details,
                                            'parc': parc_assigne,
                                            'heure_debut': heure_debut_liberte,
                                            'heure_fin': heure_fin_liberte,
                                            'groupe_id': groupe_id,
                                            'taille_groupe': 1
                                        }
                                        
                                        schedule[cheval_nom][jour].append(activite_liberte)
                                        chevaux_deja_places.append(cheval_nom)
                                        
                                        # Pour les chevaux solos, créer des réservations
                                        if cheval_nom in CHEVAUX_SOLOS and 'Round Pen' not in parc_assigne:
                                            capacite_parc = next(p['capacite'] for p in parcs_disponibles if p['nom'] == parc_assigne)
                                            
                                            for i in range(1, capacite_parc):
                                                nom_reserve = f"RESERVED_{parc_assigne.replace(' ', '_')}_{jour}_{i}"
                                                if nom_reserve not in schedule:
                                                    schedule[nom_reserve] = {j: [] for j in JOURS_SEMAINE}
                                                
                                                activite_reserve = {
                                                    'type': 'Mise en liberté',
                                                    'nom': f'Réservé pour {cheval_nom} (solo)',
                                                    'parc': parc_assigne,
                                                    'heure_debut': heure_debut_liberte,
                                                    'heure_fin': heure_fin_liberte
                                                }
                                                schedule[nom_reserve][jour].append(activite_reserve)
                                else:
                                    conflits_temporaires.append(f"Impossible de trouver un parc pour {cheval_nom} le {jour} à {lieu_cheval}")
                            else:
                                conflits_temporaires.append(f"Aucun créneau d'au moins 1h disponible pour {cheval_nom} le {jour}")
                    
                    # PLANIFICATION (3/3): Cours Passifs
                    status_text.text("Planification des cours passifs...")
                    progress_bar.progress(80)
                    
                    df_cours_autres_tries = df_cours_autres.sort_values(by=['Jour', 'Heure_début'])
                    for _, cours in df_cours_autres_tries.iterrows():
                        jour, hd, hf, comp = cours['Jour'], cours['Heure_début'], cours['Heure_fin'], cours['Exigence']
                        requis = int(cours.get('Nombre_chevaux', 0))
                        if requis == 0 or pd.isna(comp) or jour not in JOURS_SEMAINE: continue
                        candidats = [{'nom': nom, 'qualif': qualif} for nom in liste_chevaux if est_cheval_disponible(nom, jour, hd, hf, schedule) and (qualif := competences_dict.get(nom, {}).get(comp, 'Non')) in ['Oui', 'Dépannage']]
                        candidats.sort(key=lambda c: (0 if c['qualif'] == 'Oui' else 1, work_hours[c['nom']]['active'] + work_hours[c['nom']]['passive']))
                        selection = candidats[:requis]
                        duree = calculer_duree(hd, hf)
                        for cheval in selection:
                            activite = {'type': 'Cours Passif', 'nom': cours['Coursautres_nom'], 'heure_debut': hd, 'heure_fin': hf}
                            schedule[cheval['nom']][jour].append(activite)
                            work_hours[cheval['nom']]['passive'] += duree
                    
                    # Trier les activités par heure
                    for cheval_nom in liste_chevaux:
                        for jour in JOURS_SEMAINE:
                            schedule[cheval_nom][jour].sort(key=lambda x: x['heure_debut'])
                    
                    # Validation finale des conflits
                    conflits_finaux = []
                    
                    if cours_non_assignes:
                        conflits_finaux.extend(cours_non_assignes)
                    
                    # Vérifier les mises en liberté manquantes
                    for cheval_nom in liste_chevaux:
                        for jour in JOURS_SEMAINE:
                            a_mise_en_liberte = any(act['type'] == 'Mise en liberté' for act in schedule[cheval_nom][jour])
                            
                            a_reservation = False
                            for entite in schedule.keys():
                                if entite.startswith('RESERVED_'):
                                    for act in schedule[entite][jour]:
                                        if cheval_nom in act.get('nom', ''):
                                            a_reservation = True
                                            break
                            
                            if not a_mise_en_liberte and not a_reservation:
                                lieu = lieu_dict.get(cheval_nom, 'Centre')
                                conflits_finaux.append(f"{cheval_nom} ({lieu}) n'a pas de mise en liberté le {jour}")
                    
                    # Créer le rapport
                    report_data = []
                    for cheval_nom in liste_chevaux:
                        if cheval_nom.startswith('RESERVED_'):
                            continue
                            
                        max_h = df_chevaux.loc[df_chevaux['Nom_Cheval'] == cheval_nom, 'Max_heures_Travail'].iloc[0]
                        heures_actives = work_hours[cheval_nom]['active']
                        depassement_val = round(heures_actives - max_h, 2) if max_h > 0 and heures_actives > max_h else 0
                        depassement_str = f"Oui ({depassement_val}h)" if depassement_val > 0 else "Non"
                        report_data.append({
                            "Nom du Cheval": cheval_nom, 
                            "Lieu": lieu_dict.get(cheval_nom, 'Centre'),
                            "Heures Actives": f"{heures_actives:.2f}", 
                            "Heures Passives": f"{work_hours[cheval_nom]['passive']:.2f}", 
                            "Heures Max": max_h, 
                            "Dépassement": depassement_str
                        })
                    
                    # Sauvegarder dans session state
                    st.session_state.schedule = schedule
                    st.session_state.df_report = pd.DataFrame(report_data)
                    st.session_state.horaires_generes = True
                    st.session_state.conflits = conflits_finaux
                    st.session_state.df_cours_manege_tries = df_cours_manege_tries
                    st.session_state.df_cours_autres_tries = df_cours_autres_tries
                    st.session_state.liste_chevaux = liste_chevaux
                    st.session_state.work_hours = work_hours
                    st.session_state.lieu_dict = lieu_dict
                    st.session_state.parcs_par_lieu = parcs_par_lieu
                    
                    progress_bar.progress(100)
                    status_text.text("✅ Génération terminée!")
                    st.success("🎉 Les horaires ont été générés avec succès!")
                    
                    # Afficher les conflits s'il y en a
                    if conflits_finaux:
                        st.warning(f"⚠️ {len(conflits_finaux)} conflits détectés. Consultez l'onglet Visualisation pour plus de détails.")
                    
                    st.balloons()
                    
                except Exception as e:
                    st.error(f"❌ Erreur lors de la génération: {str(e)}")
                    st.exception(e)

# TAB 3: Visualisation améliorée avec tableau de statistiques
with tab3:
    if st.session_state.schedule is None:
        st.info("💡 Générez d'abord les horaires dans l'onglet 'Génération'")
    else:
        st.header("📊 Visualisation des horaires")
        
        # Afficher les conflits en premier s'il y en a
        if 'conflits' in st.session_state and st.session_state.conflits:
            with st.expander(f"⚠️ {len(st.session_state.conflits)} Conflits détectés", expanded=True):
                for conflit in st.session_state.conflits:
                    st.markdown(f'<div class="conflict-warning">⚠️ {conflit}</div>', unsafe_allow_html=True)
        
        # Sélecteur de type de vue
        col1, col2 = st.columns([3, 1])
        
        with col1:
            type_vue = st.selectbox(
                "Type de vue:",
                ["Vue complète", "Cours manège uniquement", "Mises en liberté uniquement", 
                 "Cours autres uniquement", "Par cheval", "Par jour", "Par lieu", "Tableau d'utilisation"]
            )
        
        with col2:
            if st.button("🔄 Rafraîchir"):
                st.rerun()
        
        # Sélecteur de jour seulement si nécessaire
        if type_vue in ["Par jour", "Par cheval"]:
            jour_selectionne = st.selectbox(
                "Sélectionner un jour:",
                JOURS_SEMAINE
            )
        elif type_vue == "Par lieu":
            lieu_selectionne = st.selectbox(
                "Sélectionner un lieu:",
                list(st.session_state.parcs_par_lieu.keys())
            )
        else:
            jour_selectionne = JOURS_SEMAINE[0]
        
        # Statistiques globales (sauf pour le tableau d'utilisation)
        if type_vue != "Tableau d'utilisation":
            st.markdown("### 📈 Statistiques de la semaine")
            
            col1, col2, col3, col4 = st.columns(4)
            
            # Calculer les stats pour toute la semaine
            nb_chevaux_total = len([ch for ch in st.session_state.schedule.keys() if not ch.startswith('RESERVED_')])
            total_cours_actifs = 0
            total_cours_passifs = 0
            total_libertes = 0
            
            for cheval, planning in st.session_state.schedule.items():
                if cheval.startswith('RESERVED_'):
                    continue
                for jour in JOURS_SEMAINE:
                    if jour in planning:
                        for act in planning[jour]:
                            if act['type'] == 'Cours Actif':
                                total_cours_actifs += 1
                            elif act['type'] == 'Cours Passif':
                                total_cours_passifs += 1
                            elif act['type'] == 'Mise en liberté':
                                total_libertes += 1
            
            with col1:
                st.markdown(f"""
                <div class="stats-card">
                    <div class="stats-number">{nb_chevaux_total}</div>
                    <div>Chevaux total</div>
                </div>
                """, unsafe_allow_html=True)
            
            with col2:
                st.markdown(f"""
                <div class="stats-card">
                    <div class="stats-number">{total_cours_actifs}</div>
                    <div>Cours actifs/semaine</div>
                </div>
                """, unsafe_allow_html=True)
            
            with col3:
                st.markdown(f"""
                <div class="stats-card">
                    <div class="stats-number">{total_cours_passifs}</div>
                    <div>Cours passifs/semaine</div>
                </div>
                """, unsafe_allow_html=True)
            
            with col4:
                st.markdown(f"""
                <div class="stats-card">
                    <div class="stats-number">{total_libertes}</div>
                    <div>Sorties/semaine</div>
                </div>
                """, unsafe_allow_html=True)
        
        # Affichage selon le type de vue
        st.markdown("---")
        
        if type_vue == "Tableau d'utilisation":
            # Afficher le tableau de statistiques
            if 'df_report' in st.session_state:
                afficher_tableau_statistiques(st.session_state.df_report)
            else:
                st.error("Aucune donnée de rapport disponible")
                
        elif type_vue == "Vue complète":
            # Vue hebdomadaire par type d'activité
            st.markdown("### 🏇 Horaire des cours de manège")
            manege_html = create_weekly_schedule_html(st.session_state.schedule, 'Cours Actif', JOURS_SEMAINE)
            st.markdown(manege_html, unsafe_allow_html=True)
            
            st.markdown("### 📚 Horaire des cours autres")
            autres_html = create_weekly_schedule_html(st.session_state.schedule, 'Cours Passif', JOURS_SEMAINE)
            st.markdown(autres_html, unsafe_allow_html=True)
            
            st.markdown("### 🏞️ Planning des mises en liberté")
            
            # Option pour choisir le type d'affichage
            type_affichage_global = st.radio(
                "Format d'affichage:",
                ["Vue calendrier", "Vue liste par jour"],
                horizontal=True,
                key="type_affichage_global"
            )
            
            if type_affichage_global == "Vue calendrier":
                # Afficher par lieu avec vue calendrier
                lieux_ordonnes = ['Centre', 'Repro', 'Releve']
                for lieu in lieux_ordonnes:
                    if lieu in st.session_state.parcs_par_lieu:
                        st.markdown(f"#### 📍 {lieu}")
                        liberte_html = create_park_weekly_schedule_html_by_lieu(
                            st.session_state.schedule, 
                            JOURS_SEMAINE,
                            st.session_state.lieu_dict,
                            lieu
                        )
                        st.markdown(liberte_html, unsafe_allow_html=True)
            else:
                # Vue liste par jour
                for jour in JOURS_SEMAINE:
                    st.markdown(f"#### 📅 {jour}")
                    for lieu in ['Centre', 'Repro', 'Releve']:
                        if lieu in st.session_state.parcs_par_lieu:
                            # Vérifier s'il y a des activités
                            has_activities = False
                            for cheval, planning in st.session_state.schedule.items():
                                if cheval.startswith('RESERVED_'):
                                    continue
                                if st.session_state.lieu_dict.get(cheval, 'Centre').strip() == lieu:
                                    if jour in planning:
                                        for act in planning[jour]:
                                            if act['type'] == 'Mise en liberté':
                                                has_activities = True
                                                break
                                if has_activities:
                                    break
                            
                            if has_activities:
                                liberte_html = create_park_list_view_by_lieu(
                                    st.session_state.schedule,
                                    jour,
                                    st.session_state.lieu_dict,
                                    lieu
                                )
                                st.markdown(liberte_html, unsafe_allow_html=True)
            
        elif type_vue == "Cours autres uniquement":
            st.markdown(f"### 📚 Horaire des cours autres - Semaine complète")
            autres_html = create_weekly_schedule_html(st.session_state.schedule, 'Cours Passif', JOURS_SEMAINE)
            st.markdown(autres_html, unsafe_allow_html=True)
            
        elif type_vue == "Par jour":
            st.markdown(f"### 📅 Horaire complet - {jour_selectionne}")
            
            # Cours manège du jour
            st.markdown("#### 🏇 Cours de manège")
            manege_jour = create_weekly_schedule_html(st.session_state.schedule, 'Cours Actif', [jour_selectionne])
            st.markdown(manege_jour, unsafe_allow_html=True)
            
            # Cours autres du jour
            st.markdown("#### 📚 Cours autres")
            autres_jour = create_weekly_schedule_html(st.session_state.schedule, 'Cours Passif', [jour_selectionne])
            st.markdown(autres_jour, unsafe_allow_html=True)
            
            # Mises en liberté du jour - Utiliser la nouvelle vue en liste
            st.markdown("#### 🏞️ Mises en liberté")
            
            # Option pour choisir le type d'affichage
            col_vue1, col_vue2 = st.columns([2, 1])
            with col_vue1:
                type_affichage_liberte = st.radio(
                    "Format d'affichage:",
                    ["Vue liste (recommandé)", "Vue calendrier"],
                    horizontal=True,
                    key=f"type_affichage_{jour_selectionne}"
                )
            
            # Afficher par lieu pour ce jour
            for lieu in ['Centre', 'Repro', 'Releve']:
                if lieu in st.session_state.parcs_par_lieu:
                    # Vérifier s'il y a des activités pour ce lieu ce jour
                    has_activities = False
                    for cheval, planning in st.session_state.schedule.items():
                        if cheval.startswith('RESERVED_'):
                            continue
                        if st.session_state.lieu_dict.get(cheval, 'Centre').strip() == lieu:
                            if jour_selectionne in planning:
                                for act in planning[jour_selectionne]:
                                    if act['type'] == 'Mise en liberté':
                                        has_activities = True
                                        break
                        if has_activities:
                            break
                    
                    if has_activities:
                        if type_affichage_liberte == "Vue liste (recommandé)":
                            # Utiliser la vue en liste
                            liberte_html = create_park_list_view_by_lieu(
                                st.session_state.schedule,
                                jour_selectionne,
                                st.session_state.lieu_dict,
                                lieu
                            )
                            st.markdown(liberte_html, unsafe_allow_html=True)
                        else:
                            # Utiliser la vue calendrier
                            st.markdown(f"**{lieu}:**")
                            liberte_jour = create_park_weekly_schedule_html_by_lieu(
                                st.session_state.schedule, 
                                [jour_selectionne],
                                st.session_state.lieu_dict,
                                lieu
                            )
                            st.markdown(liberte_jour, unsafe_allow_html=True)
            
        elif type_vue == "Cours manège uniquement":
            st.markdown(f"### 🏇 Horaire des cours de manège - Semaine complète")
            manege_html = create_weekly_schedule_html(st.session_state.schedule, 'Cours Actif', JOURS_SEMAINE)
            st.markdown(manege_html, unsafe_allow_html=True)
            
        elif type_vue == "Mises en liberté uniquement":
            st.markdown(f"### 🏞️ Planning des mises en liberté - Semaine complète")
            
            # Option pour choisir le type d'affichage
            type_affichage_liberte_seul = st.radio(
                "Format d'affichage:",
                ["Vue calendrier", "Vue liste par jour"],
                horizontal=True,
                key="type_affichage_liberte_seul"
            )
            
            if type_affichage_liberte_seul == "Vue calendrier":
                # Afficher un tableau par lieu
                lieux_ordonnes = ['Centre', 'Repro', 'Releve']
                
                for lieu in lieux_ordonnes:
                    if lieu in st.session_state.parcs_par_lieu:
                        st.markdown(f"#### 📍 {lieu}")
                        liberte_html = create_park_weekly_schedule_html_by_lieu(
                            st.session_state.schedule, 
                            JOURS_SEMAINE,
                            st.session_state.lieu_dict,
                            lieu
                        )
                        st.markdown(liberte_html, unsafe_allow_html=True)
                        st.markdown("---")
            else:
                # Vue liste par jour
                for jour in JOURS_SEMAINE:
                    st.markdown(f"#### 📅 {jour}")
                    jour_a_activites = False
                    
                    for lieu in ['Centre', 'Repro', 'Releve']:
                        if lieu in st.session_state.parcs_par_lieu:
                            # Vérifier s'il y a des activités
                            has_activities = False
                            for cheval, planning in st.session_state.schedule.items():
                                if cheval.startswith('RESERVED_'):
                                    continue
                                if st.session_state.lieu_dict.get(cheval, 'Centre').strip() == lieu:
                                    if jour in planning:
                                        for act in planning[jour]:
                                            if act['type'] == 'Mise en liberté':
                                                has_activities = True
                                                jour_a_activites = True
                                                break
                                if has_activities:
                                    break
                            
                            if has_activities:
                                liberte_html = create_park_list_view_by_lieu(
                                    st.session_state.schedule,
                                    jour,
                                    st.session_state.lieu_dict,
                                    lieu
                                )
                                st.markdown(liberte_html, unsafe_allow_html=True)
                    
                    if not jour_a_activites:
                        st.info(f"Aucune mise en liberté planifiée le {jour}")
                    
                    if jour != JOURS_SEMAINE[-1]:  # Pas de séparateur après le dernier jour
                        st.markdown("---")
            
        elif type_vue == "Par lieu":
            st.markdown(f"### 📍 Vue par lieu: {lieu_selectionne}")
            
            # Filtrer les chevaux du lieu sélectionné (sans les RESERVED_)
            chevaux_du_lieu = [ch for ch in st.session_state.liste_chevaux 
                             if st.session_state.lieu_dict.get(ch, 'Centre') == lieu_selectionne
                             and not ch.startswith('RESERVED_')]
            
            st.info(f"**{len(chevaux_du_lieu)} chevaux** dans ce lieu")
            
            # Créer un schedule filtré pour ce lieu
            schedule_lieu = {ch: st.session_state.schedule[ch] for ch in chevaux_du_lieu}
            
            # Afficher les mises en liberté du lieu
            st.markdown("#### 🏞️ Mises en liberté")
            
            # Option pour choisir le type d'affichage
            type_affichage_lieu = st.radio(
                "Format d'affichage:",
                ["Vue liste par jour", "Vue calendrier"],
                horizontal=True,
                key=f"type_affichage_lieu_{lieu_selectionne}"
            )
            
            if type_affichage_lieu == "Vue liste par jour":
                # Vue liste par jour pour ce lieu
                for jour in JOURS_SEMAINE:
                    # Vérifier s'il y a des activités ce jour
                    has_activities = False
                    for cheval in chevaux_du_lieu:
                        if jour in st.session_state.schedule[cheval]:
                            for act in st.session_state.schedule[cheval][jour]:
                                if act['type'] == 'Mise en liberté':
                                    has_activities = True
                                    break
                        if has_activities:
                            break
                    
                    if has_activities:
                        liberte_html = create_park_list_view_by_lieu(
                            schedule_lieu,
                            jour,
                            st.session_state.lieu_dict,
                            lieu_selectionne
                        )
                        st.markdown(liberte_html, unsafe_allow_html=True)
            else:
                # Vue calendrier
                liberte_html = create_park_weekly_schedule_html_by_lieu(
                    schedule_lieu, 
                    JOURS_SEMAINE,
                    st.session_state.lieu_dict,
                    lieu_selectionne
                )
                st.markdown(liberte_html, unsafe_allow_html=True)
            
            # Liste des chevaux du lieu
            st.markdown("#### 🐴 Chevaux du lieu")
            col1, col2, col3 = st.columns(3)
            for i, cheval in enumerate(sorted(chevaux_du_lieu)):
                with [col1, col2, col3][i % 3]:
                    st.write(f"• {cheval}")
            
        elif type_vue == "Par cheval":
            st.markdown("### 🐴 Vue par cheval")
            
            # Filtrer les chevaux pour exclure les RESERVED_
            chevaux_disponibles = [ch for ch in sorted(st.session_state.schedule.keys()) 
                                 if not ch.startswith('RESERVED_')]
            
            cheval_selectionne = st.selectbox(
                "Sélectionner un cheval:",
                chevaux_disponibles
            )
            
            if cheval_selectionne:
                # Afficher l'horaire de la semaine pour ce cheval
                st.markdown(f"#### Horaire de {cheval_selectionne}")
                
                # Informations sur la charge de travail et le lieu
                if 'df_report' in st.session_state:
                    info_cheval = st.session_state.df_report[st.session_state.df_report['Nom du Cheval'] == cheval_selectionne]
                    if not info_cheval.empty:
                        info_cheval = info_cheval.iloc[0]
                        col1, col2, col3, col4 = st.columns(4)
                        with col1:
                            st.info(f"**Lieu:** {info_cheval['Lieu']}")
                        with col2:
                            st.info(f"**Heures actives:** {info_cheval['Heures Actives']}")
                        with col3:
                            st.info(f"**Heures passives:** {info_cheval['Heures Passives']}")
                        with col4:
                            if "Oui" in str(info_cheval['Dépassement']):
                                st.error(f"**Dépassement:** {info_cheval['Dépassement']}")
                            else:
                                st.success(f"**Heures max:** {info_cheval['Heures Max']}h ✓")
                
                # Horaire de la semaine
                for jour in JOURS_SEMAINE:
                    activites = st.session_state.schedule[cheval_selectionne].get(jour, [])
                    if activites:
                        st.markdown(f"**{jour}:**")
                        for act in sorted(activites, key=lambda x: x['heure_debut']):
                            type_class = get_activity_style(act['type'])
                            st.markdown(f"""
                            <div class="course-block {type_class}" style="margin-left: 20px;">
                                {act['heure_debut'].strftime('%H:%M')} - {act['heure_fin'].strftime('%H:%M')} : 
                                <strong>{act['type']}</strong> - {act['nom']}
                            </div>
                            """, unsafe_allow_html=True)
                    else:
                        st.markdown(f"**{jour}:** _Journée libre_")

# TAB 4: Export amélioré
with tab4:
    if st.session_state.schedule is None:
        st.info("💡 Générez d'abord les horaires dans l'onglet 'Génération'")
    else:
        st.header("📥 Export des résultats")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("📄 Export texte complet")
            if st.button("Générer le rapport texte", use_container_width=True):
                # Générer le rapport complet
                rapport = []
                rapport.append("="*70)
                rapport.append(f"HORAIRES ÉQUESTRES - Généré le {datetime.now().strftime('%Y-%m-%d à %H:%M:%S')}")
                rapport.append("Version 14.0 - Système anti double-booking activé")
                rapport.append("="*70)
                rapport.append("")
                
                # RAPPORT 1: Horaires par cheval
                rapport.append("="*70)
                rapport.append("RAPPORT 1 : HORAIRE DÉTAILLÉ PAR CHEVAL")
                rapport.append("="*70)
                for cheval in sorted(st.session_state.schedule.keys()):
                    if cheval.startswith('RESERVED_'):
                        continue
                    lieu = st.session_state.lieu_dict.get(cheval, 'Centre')
                    rapport.append(f"\nHoraires pour {cheval} (Lieu: {lieu}):")
                    for jour in JOURS_SEMAINE:
                        activites = st.session_state.schedule[cheval][jour]
                        if activites:
                            rapport.append(f"  **{jour}**")
                            for act in activites:
                                rapport.append(f"    - {act['heure_debut'].strftime('%H:%M')}-{act['heure_fin'].strftime('%H:%M')} -> {act['type']}: {act['nom']}")
                        else:
                            rapport.append(f"  **{jour}**: Aucune activité planifiée.")
                
                # RAPPORT 2: Charge de travail
                rapport.append("\n" + "="*70)
                rapport.append("RAPPORT 2 : CHARGE DE TRAVAIL")
                rapport.append("="*70)
                rapport.append(st.session_state.df_report.to_string())
                
                # RAPPORT 3: Occupation des parcs
                rapport.append("\n" + "="*70)
                rapport.append("RAPPORT 3 : OCCUPATION DES PARCS")
                rapport.append("="*70)
                
                for jour in JOURS_SEMAINE:
                    rapport.append(f"\n{jour}:")
                    for lieu in st.session_state.parcs_par_lieu.keys():
                        parcs_data = {}
                        
                        for cheval, planning in st.session_state.schedule.items():
                            if cheval.startswith('RESERVED_'):
                                continue
                            if st.session_state.lieu_dict.get(cheval, 'Centre').strip() == lieu:
                                if jour in planning:
                                    for act in planning[jour]:
                                        if act['type'] == 'Mise en liberté':
                                            parc = act.get('parc', 'Parc ?')
                                            heure_key = f"{act['heure_debut'].strftime('%H:%M')}-{act['heure_fin'].strftime('%H:%M')}"
                                            
                                            if parc not in parcs_data:
                                                parcs_data[parc] = {}
                                            if heure_key not in parcs_data[parc]:
                                                parcs_data[parc][heure_key] = []
                                            parcs_data[parc][heure_key].append(cheval)
                        
                        if parcs_data:
                            rapport.append(f"  {lieu}:")
                            for parc, creneaux in sorted(parcs_data.items()):
                                for creneau, chevaux in sorted(creneaux.items()):
                                    rapport.append(f"    - {parc} ({creneau}): {', '.join(sorted(chevaux))}")
                
                # Conflits
                if st.session_state.conflits:
                    rapport.append("\n" + "="*70)
                    rapport.append("CONFLITS NON RÉSOLUS")
                    rapport.append("="*70)
                    for conflit in st.session_state.conflits:
                        rapport.append(f"- {conflit}")
                
                rapport_texte = "\n".join(rapport)
                
                # Bouton de téléchargement
                st.download_button(
                    label="📥 Télécharger le rapport texte",
                    data=rapport_texte,
                    file_name=f"horaires_equestres_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                    mime="text/plain"
                )
                st.success("✅ Rapport texte prêt au téléchargement!")
        
        with col2:
            st.subheader("📊 Export Excel")
            if st.button("Générer le fichier Excel", use_container_width=True):
                output = BytesIO()
                with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                    # Feuille 1: Horaires complets
                    all_data = []
                    for cheval in sorted(st.session_state.schedule.keys()):
                        if cheval.startswith('RESERVED_'):
                            continue
                        lieu = st.session_state.lieu_dict.get(cheval, 'Centre')
                        for jour in JOURS_SEMAINE:
                            for act in st.session_state.schedule[cheval][jour]:
                                # Extraire les détails du parc si c'est une mise en liberté
                                parc = act.get('parc', '')
                                if act['type'] == 'Mise en liberté' and parc:
                                    activite_detail = f"{parc}"
                                else:
                                    activite_detail = act['nom']
                                
                                all_data.append({
                                    'Cheval': cheval,
                                    'Lieu': lieu,
                                    'Jour': jour,
                                    'Début': act['heure_debut'].strftime('%H:%M'),
                                    'Fin': act['heure_fin'].strftime('%H:%M'),
                                    'Type': act['type'],
                                    'Activité': activite_detail,
                                    'Détails': act['nom'] if act['type'] == 'Mise en liberté' else ''
                                })
                    
                    if all_data:
                        pd.DataFrame(all_data).to_excel(writer, sheet_name='Horaires', index=False)
                    
                    # Feuille 2: Charge de travail
                    st.session_state.df_report.to_excel(writer, sheet_name='Charge de travail', index=False)
                    
                    # Feuille 3: Mises en liberté détaillées avec vérification anti double-booking
                    liberte_data = []
                    for jour in JOURS_SEMAINE:
                        for lieu in st.session_state.parcs_par_lieu.keys():
                            # Collecter les mises en liberté par parc
                            parcs_data = {}
                            
                            for cheval, planning in st.session_state.schedule.items():
                                if cheval.startswith('RESERVED_'):
                                    continue
                                if st.session_state.lieu_dict.get(cheval, 'Centre').strip() == lieu:
                                    if jour in planning:
                                        for act in planning[jour]:
                                            if act['type'] == 'Mise en liberté':
                                                parc = act.get('parc', 'Parc ?')
                                                heure_key = f"{act['heure_debut'].strftime('%H:%M')}-{act['heure_fin'].strftime('%H:%M')}"
                                                
                                                if parc not in parcs_data:
                                                    parcs_data[parc] = {}
                                                if heure_key not in parcs_data[parc]:
                                                    parcs_data[parc][heure_key] = []
                                                
                                                parcs_data[parc][heure_key].append(cheval)
                            
                            # Créer les lignes pour l'export
                            for parc, creneaux in parcs_data.items():
                                for creneau, chevaux in creneaux.items():
                                    liberte_data.append({
                                        'Jour': jour,
                                        'Lieu': lieu,
                                        'Parc': parc,
                                        'Horaire': creneau,
                                        'Nb chevaux': len(chevaux),
                                        'Chevaux': ', '.join(sorted(chevaux)),
                                        'Type': 'Solo' if len(chevaux) == 1 else f'Groupe ({len(chevaux)})'
                                    })
                    
                    if liberte_data:
                        df_liberte = pd.DataFrame(liberte_data)
                        df_liberte.to_excel(writer, sheet_name='Mises en liberté', index=False)
                    
                    # Feuille 4: Vérification anti double-booking
                    verif_data = []
                    for jour in JOURS_SEMAINE:
                        for lieu in st.session_state.parcs_par_lieu.keys():
                            parcs = st.session_state.parcs_par_lieu[lieu]
                            
                            for parc in parcs:
                                # Vérifier l'occupation pour chaque créneau de 30 minutes
                                for heure in range(8, 17):  # De 8h à 17h
                                    for minute in [0, 30]:
                                        heure_debut = time(heure, minute)
                                        heure_fin = time(heure, minute + 30) if minute == 0 else time(heure + 1, 0)
                                        
                                        result = obtenir_occupation_parc_temps_reel_v2(
                                            parc['nom'], jour, heure_debut, heure_fin, st.session_state.schedule
                                        )
                                        
                                        if result['occupation'] > 0:
                                            verif_data.append({
                                                'Jour': jour,
                                                'Lieu': lieu,
                                                'Parc': parc['nom'],
                                                'Heure': f"{heure_debut.strftime('%H:%M')}",
                                                'Capacité': parc['capacite'],
                                                'Occupation': result['occupation'],
                                                'Status': 'OK' if result['occupation'] <= parc['capacite'] else 'SURCHARGE!',
                                                'Bloqué_Solo': 'Oui' if result['status'] == 'BLOCKED_SOLO' else 'Non'
                                            })
                    
                    if verif_data:
                        df_verif = pd.DataFrame(verif_data)
                        df_verif.to_excel(writer, sheet_name='Vérif Anti Double-Booking', index=False)
                    
                    # Feuille 5: Conflits
                    if st.session_state.conflits:
                        pd.DataFrame({'Conflits': st.session_state.conflits}).to_excel(writer, sheet_name='Conflits', index=False)
                
                st.download_button(
                    label="📥 Télécharger le fichier Excel",
                    data=output.getvalue(),
                    file_name=f"horaires_equestres_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
                st.success("✅ Fichier Excel prêt au téléchargement!")

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666; padding: 20px;'>
    🐴 Planificateur d'Horaires Équestres v14.0 | Système anti double-booking + Optimisation avancée<br>
    <small>Corrections majeures: Double-booking résolu | Vue Centre forcée en liste | Tableau de statistiques intégré</small>
</div>
""", unsafe_allow_html=True)