#!/usr/bin/env python3
import argparse
from pathlib import Path

from pack import pack


ELEMENTS = """
Hydrogen H Helium He Lithium Li Beryllium Be Boron B Carbon C Nitrogen N
Oxygen O Fluorine F Neon Ne Sodium Na Magnesium Mg Aluminium Al Silicon Si
Phosphorus P Sulfur S Chlorine Cl Argon Ar Potassium K Calcium Ca
Scandium Sc Titanium Ti Vanadium V Chromium Cr Manganese Mn Iron Fe Cobalt Co
Nickel Ni Copper Cu Zinc Zn Gallium Ga Germanium Ge Arsenic As Selenium Se
Bromine Br Krypton Kr Rubidium Rb Strontium Sr Yttrium Y Zirconium Zr
Niobium Nb Molybdenum Mo Technetium Tc Ruthenium Ru Rhodium Rh Palladium Pd
Silver Ag Cadmium Cd Indium In Tin Sn Antimony Sb Tellurium Te Iodine I Xenon Xe
Caesium Cs Barium Ba Lanthanum La Cerium Ce Praseodymium Pr Neodymium Nd
Promethium Pm Samarium Sm Europium Eu Gadolinium Gd Terbium Tb Dysprosium Dy
Holmium Ho Erbium Er Thulium Tm Ytterbium Yb Lutetium Lu Hafnium Hf Tantalum Ta
Tungsten W Rhenium Re Osmium Os Iridium Ir Platinum Pt Gold Au Mercury Hg
Thallium Tl Lead Pb Bismuth Bi Polonium Po Astatine At Radon Rn Francium Fr
Radium Ra Actinium Ac Thorium Th Protactinium Pa Uranium U Neptunium Np
Plutonium Pu Americium Am Curium Cm Berkelium Bk Californium Cf Einsteinium Es
Fermium Fm
""".split()


def record(kind, text):
    return {"kind": kind, "text": text}


def link(title):
    return {"kind": "link", "text": title, "target": title}


def collection():
    elements = list(zip(ELEMENTS[::2], ELEMENTS[1::2]))
    guide = [record("paragraph", "This guide lists the first 100 chemical elements "
                    "in order of atomic number. Each number is the number of "
                    "protons in an atom of that element.")]
    articles = [{"title": "Chemical elements", "records": guide}]
    for index, (title, symbol) in enumerate(elements):
        number = index + 1
        if index % 10 == 0:
            guide.append(record("heading", f"Elements {number} to {number + 9}"))
        guide.append(link(title))
        records = [
            record("paragraph", f"{title} is the chemical element with symbol "
                   f"{symbol} and atomic number {number}."),
            record("heading", "Atomic number"),
            record("list", f"Number of protons: {number}"),
            record("heading", "Related articles"),
            link("Chemical elements"),
        ]
        if index:
            records.append(link(elements[index - 1][0]))
        if index + 1 < len(elements):
            records.append(link(elements[index + 1][0]))
        articles.append({"title": title, "records": records})
    guide.append(record("paragraph", "End of the guide. Fermium is element 100."))
    return articles


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the pWiki sample collection.")
    parser.add_argument("archive", type=Path)
    pack(collection(), parser.parse_args().archive)
