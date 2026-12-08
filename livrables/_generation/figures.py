"""Génération des schémas et graphiques des livrables TDRDOC-SCAN."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

plt.rcParams["font.family"] = "serif"
plt.rcParams["font.serif"] = ["Times New Roman", "DejaVu Serif"]
plt.rcParams["axes.unicode_minus"] = False

OUT = Path(__file__).resolve().parent / "figures"
OUT.mkdir(parents=True, exist_ok=True)

NAVY = "#1F3864"
GOLD = "#B08D3F"
GREY = "#595959"
LIGHT = "#EEF1F6"
WHITE = "#FFFFFF"
GREEN = "#3E6B3E"
RED = "#9C2B2B"


def _canvas(width=10.0, height=6.2):
    fig, ax = plt.subplots(figsize=(width, height))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
    return fig, ax


def box(ax, x, y, w, h, title, subtitle="", *, fill=LIGHT, edge=NAVY, title_color=NAVY,
        size=11.5, sub_size=8.6, lw=1.1, rounded=0.8, center=True):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.35,rounding_size={rounded}",
        linewidth=lw, edgecolor=edge, facecolor=fill, zorder=2,
    )
    ax.add_patch(patch)
    if not center:
        return
    if subtitle:
        ax.text(x + w / 2, y + h * 0.63, title, ha="center", va="center",
                fontsize=size, fontweight="bold", color=title_color, zorder=3)
        ax.text(x + w / 2, y + h * 0.30, subtitle, ha="center", va="center",
                fontsize=sub_size, color=GREY, zorder=3)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=size, fontweight="bold", color=title_color, zorder=3)


def arrow(ax, start, end, *, color=NAVY, style="-|>", lw=1.2, dashed=False, rad=0.0):
    patch = FancyArrowPatch(
        start, end, arrowstyle=style, mutation_scale=12, linewidth=lw,
        color=color, linestyle="--" if dashed else "-",
        connectionstyle=f"arc3,rad={rad}", zorder=4,
        shrinkA=2, shrinkB=2,
    )
    ax.add_patch(patch)


def band(ax, y, h, label):
    ax.add_patch(FancyBboxPatch((1.2, y), 97.6, h, boxstyle="round,pad=0.2,rounding_size=0.6",
                                linewidth=0.8, edgecolor="#C9CFDA", facecolor="#FAFBFC", zorder=1))
    ax.text(2.6, y + h, label, ha="left", va="center", fontsize=7.2,
            color="#7C879B", style="italic",
            bbox=dict(facecolor="#FAFBFC", edgecolor="none", pad=1.6), zorder=5)


# ---------------------------------------------------------------------------
# Figure 1 — Architecture
# ---------------------------------------------------------------------------
def architecture():
    fig, ax = _canvas(11, 7.0)

    ax.set_ylim(2, 95)

    band(ax, 77.0, 14.0, "PRÉSENTATION")
    box(ax, 4, 78.6, 27, 9.4, "Interface Django", "19 gabarits · thème · navigation")
    box(ax, 36, 78.6, 27, 9.4, "Tableau de bord & historique", "indicateurs · filtres · pagination")
    box(ax, 68, 78.6, 28, 9.4, "Administration", "comptes · rôles · permissions")

    band(ax, 57.0, 16.0, "SERVICES & ORCHESTRATION")
    box(ax, 4, 58.6, 22, 10.0, "API FastAPI", "/detect · /tdr-rag\n/compare · /health", size=10.5)
    box(ax, 29, 58.6, 22, 10.0, "Django ORM", "persistance des analyses\net du registre", size=10.5)
    box(ax, 54, 58.6, 20, 10.0, "Index runtime", "TF-IDF + embeddings\nen cache mémoire", size=10.5)
    box(ax, 77, 58.6, 19, 10.0, "Client OpenAI", "appels Qwen\ncompatibles OpenAI", size=10.5)

    band(ax, 33.0, 20.0, "MOTEURS DE DÉTECTION")
    box(ax, 3, 35.0, 17.5, 13.0, "TF-IDF", "unigrammes + bigrammes\ncosinus", size=10.5)
    box(ax, 22.2, 35.0, 17.5, 13.0, "Embeddings", "MiniLM multilingue\nvecteurs normalisés", size=10.5)
    box(ax, 41.4, 35.0, 17.5, 13.0, "Score hybride", "30 % lexical\n70 % sémantique", size=10.5)
    box(ax, 60.6, 35.0, 17.5, 13.0, "Passages", "paragraphes · paraphrase\ncouverture", size=10.5)
    box(ax, 79.8, 35.0, 17.5, 13.0, "RAG TDR", "top 3 · Qwen\nverdict expliqué", size=10.5)

    band(ax, 12.0, 17.0, "DONNÉES")
    box(ax, 3, 14.0, 22, 11, "PostgreSQL 16", "StudyDocument · Analysis\npermissions", size=10.5)
    box(ax, 27, 14.0, 21, 11, "Corpus de référence", "60 TDR · 60 rapports\n120 DOCX", size=10.5)
    box(ax, 50, 14.0, 20, 11, "Modèle local", "paraphrase-multilingual\nMiniLM-L12-v2", size=10.5)
    box(ax, 72, 14.0, 25, 11, "Qwen3.6-35B distant", "fournisseur compatible\nOpenAI (tunnel HTTPS)", size=10.5)

    arrows = [
        ((17.5, 78.3), (15, 69.0)),
        ((49.5, 78.3), (45, 69.0)),
        ((78, 78.3), (70, 69.0)),
        ((15, 58.3), (11.8, 48.5)),
        ((35, 58.3), (31, 48.5)),
        ((62, 58.3), (69, 48.5)),
        ((88, 58.3), (88.5, 48.5)),
        ((11.8, 34.7), (12, 25.4)),
        ((30, 34.7), (33, 25.4)),
        ((69, 34.7), (60, 25.4)),
        ((88.5, 34.7), (84, 25.4)),
    ]
    for start, end in arrows:
        arrow(ax, start, end, color="#7C879B", lw=1.0, rad=0.05)

    ax.text(50, 6.2,
            "Flux : document déposé → extraction → classement sur le corpus → analyse fine → verdict et restitution.",
            ha="center", va="center", fontsize=8.5, color=GREY, style="italic")

    fig.savefig(OUT / "architecture.png", dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Figure 2 — Parcours TDR
# ---------------------------------------------------------------------------
def parcours_tdr():
    fig, ax = _canvas(11, 6.4)
    ax.set_ylim(10, 92)

    steps = [
        (2, 72, "Dépôt", "DOCX ou PDF\n2,5 Mo max. conseillé", 15),
        (19, 72, "Extraction", "paragraphes + tableaux\nnettoyage NFKC", 15),
        (36, 72, "Classement", "TF-IDF 30 %\nsémantique 70 %", 15),
        (53, 72, "Top 3", "3 références\nparmi 120", 15),
        (70, 72, "Prompt RAG", "extraits bornés\n+ liste autorisée", 15),
        (86.5, 72, "Qwen", "température 0\n3 tentatives", 12),
    ]
    for x, y, title, subtitle, width in steps:
        box(ax, x, y, width, 14, title, subtitle, size=10.5)
    for i in range(len(steps) - 1):
        x1 = steps[i][0] + steps[i][4]
        arrow(ax, (x1 + 0.4, 79), (steps[i + 1][0] - 0.4, 79), color="#7C879B")

    box(ax, 68, 45, 27, 15, "Garde-fous", "cohérence verdict / référence\nliste blanche · champs bornés", size=10)
    box(ax, 38, 45, 26, 15, "Verdict métier", "3 cas : forte correspondance,\npartielle, aucune étude", size=10)
    box(ax, 8, 45, 26, 15, "Restitution", "justification, points communs,\ndifférences, recommandation", size=10)
    arrow(ax, (88.6, 71.4), (81.5, 60.6), color="#7C879B", rad=0.12)
    arrow(ax, (67.6, 52.5), (64.6, 52.5), color="#7C879B")
    arrow(ax, (37.6, 52.5), (34.6, 52.5), color="#7C879B")

    arrow(ax, (21, 44.6), (21, 35.4), color=NAVY)
    box(ax, 8, 19, 34, 15, "Enregistrement", "Analysis + JSON complet\nhistorique et détail", size=10.5,
        fill="#F7F4EC", edge=GOLD, title_color="#8A6A22")
    box(ax, 58, 20, 38, 13, "Si Qwen est indisponible", "HTTP 503 : aucun verdict n'est fabriqué\nà partir des seuls scores de recherche",
        size=10.5, fill="#FBECEC", edge=RED, title_color=RED)

    fig.savefig(OUT / "parcours_tdr.png", dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Figure 3 — Parcours rapport
# ---------------------------------------------------------------------------
def parcours_rapport():
    fig, ax = _canvas(11, 7.0)
    ax.set_ylim(8, 91)

    box(ax, 3, 73, 17, 13, "Rapport reçu", "DOCX ou PDF", size=10.5)
    box(ax, 23, 73, 19, 13, "Comparaison", "60 rapports\nTF-IDF + embeddings", size=10.5)
    box(ax, 45, 73, 17, 13, "Top 10", "sources classées\nscore hybride", size=10.5)
    box(ax, 65, 73, 15, 13, "Top 5", "sources\napprofondies", size=10.5)
    box(ax, 83, 73, 14, 13, "Passages", "découpage\n1 200 car.", size=10.5)

    for x1, x2 in ((20.4, 22.6), (42.4, 44.6), (62.4, 64.6), (80.4, 82.6)):
        arrow(ax, (x1, 79.5), (x2, 79.5), color="#7C879B")

    box(ax, 76, 47, 21, 15, "Rapprochement", "sémantique ≥ 0,68\nrecouvrement thématique", size=10.5)
    box(ax, 50, 47, 21, 15, "Agrégation", "moyenne sémantique\n× √couverture", size=10.5)
    box(ax, 24, 47, 21, 15, "Moteur contextuel", "9 dimensions métier\nobjet, zone, objectifs", size=10.5)
    box(ax, 3, 47, 17, 15, "Décision", "seuil 0,55\n+ verdict contextuel", size=10.5)

    arrow(ax, (86, 72.6), (86, 62.6), color="#7C879B")
    arrow(ax, (75.6, 55), (71.4, 55), color="#7C879B")
    arrow(ax, (49.6, 55), (45.4, 55), color="#7C879B")
    arrow(ax, (23.6, 55), (20.4, 55), color="#7C879B")

    arrow(ax, (11.5, 46.6), (11.5, 37), color=NAVY)
    box(ax, 3, 20, 27, 15, "SIMILAIRE", "score ≥ seuil et contexte concordant", size=10.5,
        fill="#FBECEC", edge=RED, title_color=RED)
    box(ax, 34, 20, 27, 15, "À EXAMINER", "proximité réelle mais identité ambiguë", size=10.5,
        fill="#FDF4E7", edge="#C07A1E", title_color="#8A5A15")
    box(ax, 65, 20, 32, 15, "DIFFERENT", "score sous le seuil ou divergence métier", size=10.5,
        fill="#EAF2EA", edge=GREEN, title_color=GREEN)

    ax.text(50, 10, "La décision finale reste soumise à l'appréciation d'un agent habilité.",
            ha="center", va="center", fontsize=8.5, color=GREY, style="italic")

    fig.savefig(OUT / "parcours_rapport.png", dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Figure 4 — Modèle de données
# ---------------------------------------------------------------------------
def modele_donnees():
    fig, ax = _canvas(11, 6.6)
    ax.set_ylim(0, 91)

    def entity(x, y, w, h, title, fields):
        box(ax, x, y, w, h, "", "", size=10.5, fill=WHITE, center=False)
        ax.plot([x, x + w], [y + h - 5.0, y + h - 5.0], color=NAVY, linewidth=0.8, zorder=3)
        ax.text(x + 1.6, y + h - 3.0, title, ha="left", va="center", fontsize=10.5,
                fontweight="bold", color=NAVY, zorder=3)
        for index, field in enumerate(fields):
            ax.text(x + 1.8, y + h - 8.2 - index * 3.5, field, ha="left", va="center",
                    fontsize=7.4, color="#333333", zorder=3, family="monospace")

    entity(4, 47, 44, 40, "StudyDocument (registre)",
           ["id, title, document_type", "object, sector, geographic_scope",
            "expected_results, year, budget", "file_path, status",
            "is_reference, extracted_text", "cleaned_text, embedding (JSON)",
            "content_hash, embedding_model", "indexed_at, created_at"])

    entity(54, 47, 42, 40, "Analysis (historique)",
           ["id, user_id, document_id", "document_name, mode",
            "decision, status", "hybrid/semantic/tfidf scores",
            "novelty_score", "result_json (verdict complet)",
            "duration_ms, error_message", "created_at"])

    entity(4, 8, 44, 28, "WhitelistedPassage",
           ["id, text (unique), reason", "active, created_at",
            "→ préparation (non branché)"])

    entity(54, 8, 42, 28, "Utilisateurs & droits",
           ["User (Django auth)", "Group : Utilisateur, Administrateur",
            "7 permissions métier", "Analysis filtrée par user"])

    ax.plot([48.6, 53.6], [80, 80], color=GREY, linewidth=1.0)
    ax.text(51.1, 82, "1—N", ha="center", fontsize=7.5, color=GREY)

    ax.text(50, 2.5, "Les documents candidats ne sont jamais ajoutés automatiquement au registre.",
            ha="center", fontsize=8.5, color=GREY, style="italic")

    fig.savefig(OUT / "modele_donnees.png", dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Graphiques d'avancement
# ---------------------------------------------------------------------------
def bar_chart(filename, title, labels, values, *, color=NAVY, xmax=100, width=8.6, height=4.4):
    fig, ax = plt.subplots(figsize=(width, height))
    y_positions = range(len(labels))
    bars = ax.barh(list(y_positions), values, color=color, height=0.55, zorder=3)
    ax.set_yticks(list(y_positions))
    ax.set_yticklabels(labels, fontsize=10.5)
    ax.invert_yaxis()
    ax.set_xlim(0, xmax)
    ax.set_xlabel("Taux de réalisation (%)", fontsize=9.5)
    ax.grid(axis="x", color="#DDE1E8", linewidth=0.7, zorder=0)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color("#C9CFDA")
    ax.tick_params(axis="both", colors=GREY, labelsize=8.5)
    ax.margins(y=0.06)
    if title:
        ax.set_title(title, fontsize=11.5, color=NAVY, fontweight="bold", loc="left", pad=12)
    for bar, value in zip(bars, values):
        ax.text(bar.get_width() + 1.2, bar.get_y() + bar.get_height() / 2,
                f"{value:.0f} %", va="center", fontsize=9, color=NAVY, fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT / filename, dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def charts():
    bar_chart(
        "taux_axes.png",
        "",
        ["Exigences fonctionnelles", "Composants techniques", "Lots du phasage", "Qualité et recette"],
        [59, 68, 56, 39],
    )
    bar_chart(
        "taux_lots.png",
        "",
        ["Lot 0 — Socle", "Lot 1 — Doublon", "Lot 2 — Plagiat",
         "Lot 3 — Workflow", "Lot 4 — Intégrations"],
        [60, 75, 65, 30, 10],
        color="#4A648C",
    )
    bar_chart(
        "taux_perimetre.png",
        "",
        ["Cœur de détection", "Socle documentaire", "Industrialisation"],
        [86, 74, 14],
        color=GOLD,
    )


if __name__ == "__main__":
    architecture()
    parcours_tdr()
    parcours_rapport()
    modele_donnees()
    charts()
    print("Figures générées dans", OUT)
    for path in sorted(OUT.glob("*.png")):
        print(" -", path.name, f"{path.stat().st_size/1024:.0f} Ko")
