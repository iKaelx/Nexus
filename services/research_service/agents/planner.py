def create_search_plan(query: str, depth: str) -> list[str]:
    variants = {
        'quick': [query],
        'standard': [query, f'{query} evidence and analysis', f'{query} limitations'],
        'deep': [
            query,
            f'{query} evidence and analysis',
            f'{query} recent developments',
            f'{query} expert perspectives',
            f'{query} limitations and open questions',
        ],
    }
    return variants[depth]
