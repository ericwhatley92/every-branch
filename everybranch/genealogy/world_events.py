"""Well-established historical events and changes in everyday life, for the life page's
"The world in their lifetime" section (see ``world.py``).

General history only: never about any family. Years are those commonly given in reference
works; a range is (first year, last year). ``regions`` are where it mattered most:
"WORLD", a country ("US", "GB", "IE", "CAN", "DE") or a US state ("US-TX"). ``kind`` is
"event" (something that happened) or "change" (something new that arrived in everyday life).
Keep entries short, factual and neutral, and add only what reference works agree on.
"""

from typing import NamedTuple


class Happening(NamedTuple):
    start: int
    end: int  # same as start for a single year
    regions: tuple
    text: str
    kind: str = "event"


def e(start, end, regions, text, kind="event"):
    return Happening(start, end or start, tuple(regions.split()), text, kind)


EVENTS = [
    # --- 18th and 19th centuries ---------------------------------------------------------
    e(1756, 1763, "WORLD", "The Seven Years' War is fought in Europe, North America and India"),
    e(1775, 1783, "US", "The American Revolutionary War"),
    e(1776, 0, "US", "The Declaration of Independence is signed"),
    e(1789, 0, "WORLD", "The French Revolution begins"),
    e(1789, 0, "US", "George Washington becomes the first U.S. president"),
    e(1796, 0, "WORLD", "Edward Jenner develops the smallpox vaccine", "change"),
    e(1803, 0, "US", "The Louisiana Purchase doubles the size of the United States"),
    e(1807, 0, "US", "Robert Fulton's steamboat begins service on the Hudson River", "change"),
    e(1812, 1815, "US CAN", "The War of 1812 between the United States and Britain"),
    e(1815, 0, "WORLD", "The Battle of Waterloo ends the Napoleonic Wars"),
    e(1825, 0, "US-NY", "The Erie Canal opens across New York"),
    e(1830, 0, "WORLD", "The first steam passenger railway opens in England", "change"),
    e(1830, 0, "US", "The Indian Removal Act leads to the forced removal of Native nations"),
    e(1839, 0, "WORLD", "Photography is announced to the world (the daguerreotype)", "change"),
    e(1844, 0, "US", "Samuel Morse sends the first long-distance telegraph message", "change"),
    e(1845, 1852, "IE", "The Great Famine: about a million die and a million more emigrate"),
    e(1846, 1848, "US", "The Mexican-American War"),
    e(1848, 0, "US-NY", "The Seneca Falls Convention calls for women's rights"),
    e(1848, 1855, "US-CA", "The California Gold Rush"),
    e(1861, 1865, "US", "The American Civil War"),
    e(1863, 0, "US", "The Emancipation Proclamation"),
    e(1865, 0, "US", "President Lincoln is assassinated; the 13th Amendment abolishes slavery"),
    e(1867, 0, "CAN", "Canadian Confederation creates the Dominion of Canada"),
    e(1867, 0, "US-AK", "The United States buys Alaska from Russia"),
    e(1869, 0, "US", "The first transcontinental railroad is completed", "change"),
    e(1871, 0, "US-IL", "The Great Chicago Fire"),
    e(1876, 0, "WORLD", "Alexander Graham Bell patents the telephone", "change"),
    e(1879, 0, "WORLD", "Thomas Edison demonstrates a practical electric light bulb", "change"),
    e(1886, 0, "WORLD", "Karl Benz builds the first gasoline-powered automobile", "change"),
    e(1886, 0, "US-NY", "The Statue of Liberty is dedicated in New York Harbor"),
    e(1889, 0, "US-PA", "The Johnstown Flood"),
    e(1895, 0, "WORLD", "X-rays are discovered", "change"),
    e(1896, 0, "WORLD", "The first modern Olympic Games are held in Athens"),
    e(1898, 0, "US", "The Spanish-American War"),
    # --- 1900-1945 ---------------------------------------------------------------------------
    e(1900, 0, "US-TX", "The Galveston hurricane, the deadliest natural disaster in U.S. history"),
    e(1901, 0, "GB CAN", "Queen Victoria dies after 63 years on the throne"),
    e(1903, 0, "WORLD", "The Wright brothers make the first powered airplane flight", "change"),
    e(1903, 0, "US-NC", "The Wright brothers' first flight at Kitty Hawk, North Carolina"),
    e(1906, 0, "US-CA", "The San Francisco earthquake and fire"),
    e(1907, 0, "US-OK", "Oklahoma becomes a state"),
    e(1908, 0, "US", "Ford's Model T goes on sale, bringing cars to ordinary families", "change"),
    e(1912, 0, "WORLD", "The Titanic sinks on its first voyage"),
    e(1912, 0, "US-NM US-AZ", "New Mexico and Arizona become states"),
    e(1913, 0, "US", "Ford's moving assembly line begins mass production", "change"),
    e(1914, 1918, "WORLD", "The First World War"),
    e(1916, 0, "IE", "The Easter Rising in Dublin"),
    e(1917, 0, "US", "The United States enters the First World War"),
    e(1917, 0, "CAN", "The Halifax Explosion"),
    e(1918, 1920, "WORLD", "The influenza pandemic kills tens of millions worldwide"),
    e(1918, 0, "GB", "Women over 30 win the right to vote in Britain"),
    e(1919, 1921, "IE", "The Irish War of Independence"),
    e(1920, 0, "US", "The 19th Amendment gives women the right to vote"),
    e(1920, 1933, "US", "Prohibition: alcohol is banned across the United States"),
    e(1920, 0, "US", "The first commercial radio broadcast (KDKA, Pittsburgh)", "change"),
    e(1921, 0, "US-OK", "The Tulsa Race Massacre"),
    e(1922, 0, "IE", "The Irish Free State is established"),
    e(1927, 0, "US-MS US-LA US-AR", "The Great Mississippi Flood"),
    e(1927, 0, "WORLD", "The first feature-length talking picture, The Jazz Singer", "change"),
    e(1928, 0, "WORLD", "Alexander Fleming discovers penicillin", "change"),
    e(1929, 0, "US", "The Wall Street Crash"),
    e(1929, 1939, "WORLD", "The Great Depression"),
    e(1930, 1939, "US-OK US-KS US-TX US-CO US-NM", "The Dust Bowl drives families from the plains"),
    e(1933, 0, "US", "The New Deal begins under President Franklin D. Roosevelt"),
    e(1933, 0, "DE", "Adolf Hitler comes to power in Germany"),
    e(1935, 0, "US", "The Social Security Act becomes law"),
    e(1936, 0, "US", "The Rural Electrification Act brings power lines to farms", "change"),
    e(1936, 0, "GB", "King Edward VIII abdicates"),
    e(1937, 0, "US-OH US-KY US-IN US-WV", "The Ohio River flood"),
    e(1937, 0, "US-NJ", "The Hindenburg airship disaster"),
    e(1939, 1945, "WORLD", "The Second World War"),
    e(1940, 1941, "GB", "The Blitz: German bombing of British cities"),
    e(1941, 0, "US", "Pearl Harbor is attacked and the United States enters the war"),
    e(1944, 0, "WORLD", "D-Day: the Allied landings in Normandy"),
    e(1945, 0, "WORLD", "The war ends after the atomic bombings of Hiroshima and Nagasaki"),
    e(1945, 0, "WORLD", "The United Nations is founded"),
    # --- 1946-1999 ----------------------------------------------------------------------------
    e(1947, 0, "WORLD", "India and Pakistan become independent"),
    e(1947, 0, "WORLD", "The transistor is invented", "change"),
    e(1947, 0, "US-TX", "The Texas City disaster"),
    e(1947, 1991, "WORLD", "The Cold War between the United States and the Soviet Union"),
    e(1948, 0, "GB", "The National Health Service is founded"),
    e(1949, 0, "WORLD", "The People's Republic of China is founded"),
    e(1950, 1953, "WORLD", "The Korean War"),
    e(1950, 1959, "US", "Television becomes a fixture of American homes", "change"),
    e(1953, 0, "GB", "Queen Elizabeth II is crowned"),
    e(1954, 0, "US", "Brown v. Board of Education rules school segregation unconstitutional"),
    e(1955, 0, "WORLD", "Jonas Salk's polio vaccine is declared safe and effective", "change"),
    e(1955, 1975, "WORLD", "The Vietnam War"),
    e(1956, 0, "US", "The Interstate Highway System is begun", "change"),
    e(1957, 0, "WORLD", "The Soviet Union launches Sputnik, the first satellite"),
    e(1958, 0, "WORLD", "Jet airliners begin regular transatlantic service", "change"),
    e(1959, 0, "US-AK US-HI", "Alaska and Hawaii become states"),
    e(1960, 0, "US", "The birth control pill is approved", "change"),
    e(1961, 0, "DE WORLD", "The Berlin Wall is built"),
    e(1962, 0, "WORLD", "The Cuban Missile Crisis"),
    e(1963, 0, "US", "President John F. Kennedy is assassinated"),
    e(1964, 0, "US", "The Civil Rights Act outlaws segregation"),
    e(1964, 0, "US-AK", "The Great Alaska earthquake"),
    e(1965, 0, "US", "The Voting Rights Act and Medicare become law"),
    e(1967, 0, "WORLD", "The first human heart transplant", "change"),
    e(1968, 0, "US", "Martin Luther King Jr. and Robert F. Kennedy are assassinated"),
    e(1969, 0, "WORLD", "Apollo 11: people walk on the Moon"),
    e(
        1969,
        0,
        "WORLD",
        "The first message is sent over ARPANET, forerunner of the internet",
        "change",
    ),
    e(1973, 0, "WORLD", "The oil crisis brings fuel shortages"),
    e(1973, 0, "WORLD", "The first handheld mobile phone call", "change"),
    e(1980, 0, "US-WA", "Mount St. Helens erupts"),
    e(
        1981,
        0,
        "WORLD",
        "The IBM Personal Computer brings computers into homes and offices",
        "change",
    ),
    e(1986, 0, "US", "The Space Shuttle Challenger disaster"),
    e(1986, 0, "WORLD", "The Chernobyl nuclear disaster"),
    e(1989, 0, "WORLD DE", "The Berlin Wall falls"),
    e(1990, 0, "DE", "Germany is reunified"),
    e(1991, 0, "WORLD", "The Soviet Union dissolves"),
    e(1991, 0, "WORLD", "The World Wide Web becomes publicly available", "change"),
    e(1992, 0, "US-FL", "Hurricane Andrew"),
    e(1994, 0, "US-CA", "The Northridge earthquake"),
    e(1995, 0, "US-OK", "The Oklahoma City bombing"),
    e(1998, 0, "IE GB", "The Good Friday Agreement"),
    # --- 2000 onwards --------------------------------------------------------------------------
    e(2001, 0, "US WORLD", "The September 11 attacks"),
    e(2005, 0, "US-LA US-MS", "Hurricane Katrina"),
    e(2007, 0, "WORLD", "Smartphones arrive with the first iPhone", "change"),
    e(2007, 2009, "WORLD", "The Great Recession"),
    e(2008, 0, "US", "Barack Obama is elected the first Black U.S. president"),
    e(2020, 2023, "WORLD", "The COVID-19 pandemic"),
]
