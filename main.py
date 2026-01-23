#!/usr/bin/env python3
"""
Interface CLI pour l'assistant de voyage SNCF.
Permet de rechercher des trajets et des départs en langage naturel.
"""
import sys
import os

# Ajouter le répertoire racine au path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from resolver.travel_agent import TravelAgent


def print_banner():
    """Affiche la bannière de l'application."""
    banner = """
╔══════════════════════════════════════════════════════════════╗
║              🚂 Assistant de Voyage SNCF 🚂                  ║
║                                                              ║
║  Posez vos questions en langage naturel:                     ║
║  • "Je veux aller de Paris à Lyon demain à 14h"              ║
║  • "Prochains départs à Montparnasse"                        ║
║  • "Trajet Marseille Bordeaux vendredi matin"                ║
║                                                              ║
║  Tapez 'quit' ou 'q' pour quitter                            ║
╚══════════════════════════════════════════════════════════════╝
"""
    print(banner)


def interactive_mode():
    """Mode interactif avec boucle de questions."""
    print_banner()

    try:
        agent = TravelAgent()
    except Exception as e:
        print(f"❌ Erreur lors de l'initialisation: {e}")
        print("Vérifiez que votre clé API SNCF est configurée dans config.py")
        return

    while True:
        try:
            print()
            query = input("🎤 Votre demande: ").strip()

            if not query:
                continue

            if query.lower() in ["quit", "q", "exit", "quitter"]:
                print("\n👋 Au revoir!")
                break

            if query.lower() in ["help", "aide", "?"]:
                print_banner()
                continue

            # Traiter la requête
            result = agent.process_query(query)
            response = agent.format_response(result)
            print("\n" + response)

        except KeyboardInterrupt:
            print("\n\n👋 Au revoir!")
            break
        except Exception as e:
            print(f"\n❌ Erreur: {e}")


def single_query_mode(query: str):
    """Mode requête unique depuis la ligne de commande."""
    try:
        agent = TravelAgent()
        result = agent.process_query(query)
        response = agent.format_response(result)
        print(response)
    except Exception as e:
        print(f"❌ Erreur: {e}")
        sys.exit(1)


def main():
    """Point d'entrée principal."""
    if len(sys.argv) > 1:
        # Mode requête unique
        query = " ".join(sys.argv[1:])
        single_query_mode(query)
    else:
        # Mode interactif
        interactive_mode()


if __name__ == "__main__":
    main()
