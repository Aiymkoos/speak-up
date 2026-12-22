"""Conservative offline task checks. Each group is required, alternatives use |."""
import re

PRICE = r"how much|what.+(?:price|cost|total)|how expensive|(?:bill|check|price) please"
TASKS = {
    "intro": [
        (r"(?:my name(?:'s| is)?|call me|i am|i'm) \S+",),
        (r"\d{1,2}|ten|eleven|twelve|\w+teen|twenty",),
        (r"from \w+|live in \w+|kazakhstan|almaty|astana",),
        (r"(?:do|are|have|can|would|is|does|what|where|how|why|when|who) .+",),
        (r"bye|goodbye|see you|see ya|tomorrow|later",),
    ],
    "cafe": [
        (r"(?:(?:can|could|may) i (?:have|get|order)|(?:give|bring) me|i(?:'d like| would like| want| will have|'ll have|'ll take)) .+|(?:^|^yes )(?:a |an |some |two |one )?(?:chicken |cheese )?(?:pizza|sandwich|burger|cheeseburger|soup|fries|salad|pasta|cake|rice|fish|steak|sushi|hot dog)(?: please)?$",),
        (r"^(?:(?:yes|sure|just|and|please|ok|i'd like|i would like|i want|i'll have|i'll take|i will have|(?:give|bring) me|(?:can|could|may) i (?:have|get|order)|a|an|one|two|some|cup of|glass of|bottle of|black|green|hot|cold|sparkling|orange|apple|iced|small|large) )*(?:juice|water|coffee|tea|cola|coke|milk|lemonade|smoothie|soda|latte|espresso|milkshake|cappuccino|chocolate)(?: with (?:milk|sugar|ice))?(?: please| thanks| thank you)?$|^no(?: thanks| thank you)?$",),
        (r"^here(?: please)?$|for here|to go|take ?away|eat (?:it )?(?:here|in)|stay here|with me",),
        (PRICE,),
        (r"(?:^|by |with |in |my |pay |use )(?:cash|card|credit card|debit card|visa|apple pay|kaspi)",r"thanks|thank you"),
    ],
    "school": [
        (r"sorry|apologize|apologies",r"bus|traffic|overslept|because|missed|woke|train|alarm|sick|rain"),
        (r"yes|no|did|didn't|forgot|done|finished|here it is",),
        (r"what|which|do we|is there|can you",r"homework|tomorrow|exercise|page|task|assignment"),
        (r"clear|understand|repeat|again|got it|yes|say that",),
    ],
    "shop": [
        (r"gift|present|for my friend|for a friend",),
        (r"size (?:\d{1,3}|xs|s|m|l|xl|xxl)|small|medium|large|xs|s|m|l|xl|xxl|^\d{1,3}(?: please)?$",),
        (r"like|love|nice|beautiful|great|cool|perfect|yes|no",PRICE),
        (r"yes|no|bag", r"card|cash|money|pay"),
    ],
    "directions": [
        (r"station",r"where|how|way|find|which|directions"),
        (r"left|right|turn|repeat|again|which way",),
        (r"how long|how far|how many minutes|is it far|how much time",),
        (r"thank you|thanks|thank you so much",),
    ],
    "airport": [
        (r"(?:flying|going|fly|headed|bound)? ?to \w+|london|istanbul|dubai|astana|almaty",),
        (r"here|passport|there you go",),
        (r"no|none|one|two|three|four|\d+|only hand|just hand|a bag|a suitcase",),
        (r"window|aisle",),
    ],
}


def fits(scenario, index, text, name):
    value = " ".join(re.sub(r"[^a-z0-9'а-яёәғқңөұүһі]+", " ", text.lower().replace("’", "'")).split())
    if (scenario,index) in {("intro",2),("airport",3),("shop",1),("cafe",0),("cafe",2),("cafe",4)}:
        if re.search(r"\b(?:not|never|don't|dont|isn't|won't|can't|hate|dislike)\b", value):
            return False
    if scenario == "intro" and index == 0 and value and value == name.lower():
        return True
    if scenario == "cafe" and index == 0 and re.search(r"\b(?:coffee|tea|water|juice|cola|drink|to go home)\b", value):
        return False
    return all(re.search(rf"\b(?:{pattern})\b", value) for pattern in TASKS[scenario][index])


def fits_patterns(groups: list[str], text: str) -> bool:
    """Проверка шага своей темы: каждая группа должна найтись. Знак вопроса превращается в слово qmark."""
    value = " ".join(re.sub(r"[^a-z0-9'а-яёәғқңөұүһі]+", " ", text.lower().replace("’", "'").replace("?", " qmark ")).split())
    if re.search(r"\b(?:not|never|don't|dont|can't|hate)\b", value) and len(value.split()) < 3:
        return False
    return bool(value) and all(re.search(rf"\b(?:{pattern})\b", value) for pattern in groups)
