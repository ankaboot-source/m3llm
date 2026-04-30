// m3llm Theme Tester - Copy/Paste in Browser Console
// Run this on your OpenWebUI page to test the m3llm theme

(function() {
    console.log('%c🎨 m3llm Theme Loader', 'font-size: 16px; font-weight: bold; color: #720603;');
    console.log('%cLoading Coffee/Mocha theme with Harmattan font...', 'color: #D4C4B4;');

    // Color palette
    const colors = {
        darkCoffee: '#3D2B20',
        deepMocha: '#4A3A30',
        paleOak: '#D4C4B4',
        softLimen: '#EBE4DA',
        limen: '#F5EFE6',
        floralWhite: '#FFF8ED',
        darkRed: '#720603'
    };

    // CSS to inject
    const m3llmStyles = `
/* m3llm Theme - Coffee/Mocha with Harmattan */
@import url('https://fonts.googleapis.com/css2?family=Harmattan:wght@400;500;600;700&display=swap');

:root {
    --m3llm-dark-coffee: ${colors.darkCoffee};
    --m3llm-deep-mocha: ${colors.deepMocha};
    --m3llm-pale-oak: ${colors.paleOak};
    --m3llm-soft-limen: ${colors.softLimen};
    --m3llm-limen: ${colors.limen};
    --m3llm-floral-white: ${colors.floralWhite};
    --m3llm-dark-red: ${colors.darkRed};
}

.m3llm-theme {
    /* Base fonts */
    font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif !important;
}

.m3llm-theme * {
    font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif !important;
}

.m3llm-theme body {
    background-color: ${colors.darkCoffee} !important;
    color: ${colors.limen} !important;
}

.m3llm-theme .bg-white,
.m3llm-theme .bg-gray-50,
.m3llm-theme .bg-gray-100,
.m3llm-theme [class*="bg-white"],
.m3llm-theme [class*="bg-gray-"] {
    background-color: ${colors.deepMocha} !important;
}

.m3llm-theme .bg-black,
.m3llm-theme .dark\\:bg-gray-800,
.m3llm-theme .dark\\:bg-gray-900 {
    background-color: ${colors.darkCoffee} !important;
}

.m3llm-theme .text-gray-100,
.m3llm-theme .text-gray-200,
.m3llm-theme .text-gray-300,
.m3llm-theme .text-gray-400,
.m3llm-theme .text-gray-500,
.m3llm-theme .text-gray-600,
.m3llm-theme .text-gray-700,
.m3llm-theme .dark\\:text-gray-100,
.m3llm-theme .dark\\:text-gray-200,
.m3llm-theme .dark\\:text-gray-300,
.m3llm-theme .dark\\:text-gray-400 {
    color: ${colors.softLimen} !important;
}

.m3llm-theme .text-gray-800,
.m3llm-theme .text-gray-900,
.m3llm-theme .dark\\:text-gray-800,
.m3llm-theme .dark\\:text-gray-900 {
    color: ${colors.darkCoffee} !important;
}

.m3llm-theme .border,
.m3llm-theme .border-gray-100,
.m3llm-theme .border-gray-200,
.m3llm-theme .border-gray-300,
.m3llm-theme .dark\\:border-gray-700,
.m3llm-theme .dark\\:border-gray-800 {
    border-color: ${colors.paleOak}40 !important;
}

.m3llm-theme button,
.m3llm-theme [class*="rounded-lg"],
.m3llm-theme [class*="rounded-md"] {
    border-radius: 6px !important;
}

.m3llm-theme button {
    font-family: 'Harmattan', 'Vazirmatn', system-ui, sans-serif !important;
}

.m3llm-theme .bg-emerald-600,
.m3llm-theme .bg-blue-600,
.m3llm-theme .bg-indigo-600,
.m3llm-theme button[class*="bg-"][class*="600"] {
    background-color: ${colors.darkRed} !important;
}

.m3llm-theme button[class*="hover"]:hover {
    background-color: #8A0604 !important;
}

.m3llm-theme input,
.m3llm-theme textarea {
    background-color: ${colors.deepMocha} !important;
    border: 1px solid ${colors.paleOak}40 !important;
    color: ${colors.limen} !important;
    border-radius: 6px !important;
}

.m3llm-theme input::placeholder,
.m3llm-theme textarea::placeholder {
    color: ${colors.paleOak}80 !important;
}

.m3llm-theme a {
    color: ${colors.paleOak} !important;
}

.m3llm-theme a:hover {
    color: ${colors.softLimen} !important;
}

.m3llm-theme code,
.m3llm-theme pre {
    background-color: ${colors.deepMocha} !important;
    border-radius: 6px !important;
}

.m3llm-theme #chat-input,
.m3llm-theme [id*="chat"],
.m3llm-theme [id*="input"] {
    background-color: ${colors.deepMocha} !important;
}

.m3llm-theme #nav,
.m3llm-theme [class*="sidebar"],
.m3llm-theme [class*="sidebar"] {
    background-color: ${colors.darkCoffee} !important;
}

.m3llm-theme ::-webkit-scrollbar-thumb {
    background-color: ${colors.deepMocha} !important;
    border-radius: 9999px !important;
}

.m3llm-theme ::-webkit-scrollbar-track {
    background-color: transparent !important;
}

/* SVG Icons */
.m3llm-theme svg,
.m3llm-theme [class*="w-4"],
.m3llm-theme [class*="w-5"] {
    fill: ${colors.paleOak} !important;
}

/* Focus states */
.m3llm-theme button:focus,
.m3llm-theme input:focus,
.m3llm-theme textarea:focus {
    outline: 2px solid ${colors.darkRed} !important;
    outline-offset: 2px !important;
}

/* Active/selected states */
.m3llm-theme [class*="active"],
.m3llm-theme [aria-selected="true"] {
    background-color: ${colors.darkRed} !important;
}

/* Message bubbles */
.m3llm-theme [class*="message"],
.m3llm-theme [class*="bubble"] {
    background-color: ${colors.deepMocha} !important;
}
`;

    // Create style element
    const styleEl = document.createElement('style');
    styleEl.id = 'm3llm-theme-styles';
    styleEl.textContent = m3llmStyles;

    // Add theme class to body
    document.body.classList.add('m3llm-theme');

    // Try to inject styles
    const existing = document.getElementById('m3llm-theme-styles');
    if (existing) {
        existing.replaceWith(styleEl);
    } else {
        document.head.appendChild(styleEl);
    }

    // Also try to find root element and add class
    const root = document.getElementById('root') || document.querySelector('#root') || document.querySelector('.app') || document.body;
    if (root) {
        root.classList.add('m3llm-theme');
    }

    console.log('%c✅ m3llm Theme Applied!', 'color: #D4C4B4; font-size: 14px;');
    console.log('%cColors loaded:', 'color: #D4C4B4;', colors);
    console.log('%cFont: Harmattan', 'font-family: Harmattan;');

    // Return control info
    return {
        theme: 'm3llm',
        colors: colors,
        remove: function() {
            document.body.classList.remove('m3llm-theme');
            const style = document.getElementById('m3llm-theme-styles');
            if (style) style.remove();
            console.log('%cTheme removed', 'color: #720603;');
        }
    };
})();

// Instructions:
// 1. Open browser console (F12 or Cmd+Option+J)
// 2. Paste this entire script
// 3. Press Enter
// 4. The theme should apply immediately
//
// To remove: m3llmTheme.remove() or refresh the page