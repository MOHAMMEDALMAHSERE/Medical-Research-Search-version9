const examples = JSON.parse(document.getElementById("examples").textContent),
    mode = document.querySelector('#mode'),
    query = document.querySelector('#q');

function update() {
    document.querySelector('#options').hidden = mode.value !== 'Ranked';
    query.placeholder = examples[mode.value] || '';
    document.querySelector('#hint').textContent = ({
        'Ranked': 'TF-IDF and cosine similarity. Added terms carry 25% of their usual TF-IDF weight.',
        'Keyword': 'Match all processed terms in any order.',
        'Boolean': 'Use AND, OR, NOT and parentheses.',
        'Exact phrase': 'Use double quotes. Word order and stopwords count.',
        'Proximity': 'Use term NEAR/k term. Distance is measured in token positions, in either order.'
    })[mode.value] || '';
}
const toggle = document.querySelector('[name=expand]'),
    strategy = document.querySelector('#method');

function refresh() {
    update();
    strategy.disabled = !toggle.checked;
    if (mode.value === 'Ranked') document.querySelector('#hint').textContent = !toggle.checked ? 'Original TF-IDF search. Turn on expansion to compare methods.' : strategy.value === 'v3' ? 'Up to one dictionary term and two suggestions from the first five papers. Added terms carry 25% weight.' : 'Up to three dictionary terms at 25% weight.'
}
mode.onchange = toggle.onchange = strategy.onchange = refresh;
refresh();
