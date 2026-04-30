// m3llm Theme - Bookmarklet Version
// 1. Create a new bookmark in your browser
// 2. Paste this code as the URL (javascript:...)
// 3. Click the bookmark when on OpenWebUI to toggle the theme

javascript:(function(){
    var d=document,b=d.body,c=c=>console.log('%c'+c,'color: #720603; font-size: 14px;');
    if(d.getElementById('m3llm-style')){
        d.getElementById('m3llm-style').remove();
        b.classList.remove('m3llm-active');
        c('Theme OFF');
        return;
    }
    b.classList.add('m3llm-active');
    var s=d.createElement('style');
    s.id='m3llm-style';
    s.textContent=':root{--m3-coffee:#3D2B20;--m3-mocha:#4A3A30;--m3-oak:#D4C4B4;--m3-limen:#F5EFE6;--m3-soft:#EBE4DA;--m3-red:#720603}'+
    '.m3llm-active,*{font-family:"Harmattan","Vazirmatn",system-ui,sans-serif!important}'+
    '.m3llm-active body{background:#3D2B20;color:#F5EFE6}'+
    '.m3llm-active .bg-white,.m3llm-active [class*="bg-gray"]{background:#4A3A30!important}'+
    '.m3llm-active .bg-black,.m3llm-active .dark\\:bg-gray-900{background:#3D2B20!important}'+
    '.m3llm-active .text-gray-300,.m3llm-active .text-gray-400{color:#D4C4B4!important}'+
    '.m3llm-active input,.m3llm-active textarea{background:#4A3A30!important;border-color:#D4C4B440!important;color:#F5EFE6!important;border-radius:6px}'+
    '.m3llm-active button{background:#720603!important;border-radius:6px}'+
    '.m3llm-active ::-webkit-scrollbar-thumb{background:#4A3A30;border-radius:9999px}'+
    '.m3llm-active svg{width:16px;height:16px;fill:#D4C4B4}';
    d.head.appendChild(s);
    c('m3llm Theme ON - Dark Coffee');
})();