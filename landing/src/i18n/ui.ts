export const languages = { fr: 'français', ar: 'عربي تونسي' } as const;
export type Lang = keyof typeof languages;
export const defaultLang: Lang = 'fr';
export const rtlLocales: Lang[] = ['ar'];
export const isRtl = (lang: string): boolean => rtlLocales.includes(lang as Lang);