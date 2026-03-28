// Generate Flow
const generateForm = document.getElementById('generateForm');
const generateBtn = document.getElementById('generateBtn');
const resultsArea = document.getElementById('resultsArea');
const markdownPreview = document.getElementById('markdownPreview');
const rawContent = document.getElementById('rawContent');
const matchTitle = document.getElementById('matchTitle');
const matchScore = document.getElementById('matchScore');
const copyBtn = document.getElementById('copyBtn');

if (generateForm) {
    generateForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const reqText = document.getElementById('requirement').value;
        const refine = document.getElementById('refine').checked;
        
        // UI Loading State
        const btnText = generateBtn.querySelector('.btn-text');
        const loader = generateBtn.querySelector('.loader');
        btnText.textContent = 'Generating...';
        loader.classList.remove('hidden');
        generateBtn.disabled = true;
        
        try {
            const res = await fetch('/api/generate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ requirement: reqText, refine: refine })
            });
            
            const data = await res.json();
            
            if (data.status === 'success') {
                resultsArea.classList.remove('hidden');
                matchTitle.textContent = data.match;
                matchScore.textContent = `${data.score}% Match`;
                
                // Set logic for markdown parsing
                rawContent.textContent = data.content;
                markdownPreview.innerHTML = marked.parse(data.content);
                
                // scroll to results
                resultsArea.scrollIntoView({ behavior: 'smooth', block: 'start' });
            } else {
                alert('No matches found. Try modifying your requirement description.');
            }
        } catch (err) {
            console.error(err);
            alert('Failed to generate prompt. See console for details.');
        } finally {
            btnText.textContent = 'Generate Prompt';
            loader.classList.add('hidden');
            generateBtn.disabled = false;
        }
    });
}

// Copy Action
if (copyBtn) {
    copyBtn.addEventListener('click', async () => {
        const text = rawContent.textContent;
        await navigator.clipboard.writeText(text);
        
        const originalText = copyBtn.innerHTML;
        copyBtn.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"></polyline></svg> Copied!';
        copyBtn.style.color = 'var(--success)';
        copyBtn.style.borderColor = 'var(--success)';
        
        setTimeout(() => {
            copyBtn.innerHTML = originalText;
            copyBtn.style.color = '';
            copyBtn.style.borderColor = '';
        }, 2000);
    });
}

// Feedback Flow
const feedbackForm = document.getElementById('feedbackForm');
const saveFeedbackBtn = document.getElementById('saveFeedbackBtn');
const feedbackResult = document.getElementById('feedbackResult');
const savedTitle = document.getElementById('savedTitle');

if (feedbackForm) {
    feedbackForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const reqText = document.getElementById('fbRequirement').value;
        const promptText = document.getElementById('fbPrompt').value;
        const notesText = document.getElementById('fbNotes').value;
        
        const btnText = saveFeedbackBtn.querySelector('.btn-text');
        const loader = saveFeedbackBtn.querySelector('.loader');
        btnText.textContent = 'Saving...';
        loader.classList.remove('hidden');
        saveFeedbackBtn.disabled = true;
        
        try {
            const res = await fetch('/api/save', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ requirement_text: reqText, used_prompt: promptText, notes: notesText })
            });
            
            const data = await res.json();
            
            if (data.status === 'success') {
                feedbackForm.parentElement.classList.add('hidden');
                feedbackResult.classList.remove('hidden');
                savedTitle.textContent = data.title;
            }
        } catch (err) {
            console.error(err);
            alert('Failed to save feedback.');
        } finally {
            btnText.textContent = 'Save to Library';
            loader.classList.add('hidden');
            saveFeedbackBtn.disabled = false;
        }
    });
}

// Seed Data Action
const seedBtn = document.getElementById('seedBtn');
if (seedBtn) {
    seedBtn.addEventListener('click', async () => {
        if (!confirm('This will load starter prompts into your library. Proceed?')) return;
        
        const originalText = seedBtn.textContent;
        seedBtn.textContent = 'Seeding...';
        seedBtn.disabled = true;
        
        try {
            const res = await fetch('/api/seed', { method: 'POST' });
            if (res.ok) {
                window.location.reload();
            }
        } catch (err) {
            console.error(err);
            alert('Seeding failed.');
            seedBtn.textContent = originalText;
            seedBtn.disabled = false;
        }
    });
}
