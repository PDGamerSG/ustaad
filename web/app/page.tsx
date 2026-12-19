import { ArrowRight } from "lucide-react";
import Link from "next/link";

const job = [
  { who: "Mechanic", lang: "hi", text: "पिकअप नहीं है, सीटी की आवाज़ आती है", en: "No pickup, and a whistling sound" },
  {
    who: "Ustaad",
    lang: "hi",
    text: "टर्बो से इंटरकूलर तक की होज़ देखिए। क्या कट, ढीला क्लैम्प या तेल का निशान है?",
    en: "Check the hoses from turbo to intercooler. Is there a split, a loose clamp or an oil mark?",
  },
  { who: "Mechanic", lang: "hi", text: "हाँ", en: "Yes" },
  { who: "Ustaad", lang: "hi", text: "टर्बो होज़ में लीक", en: "Leaking turbo hose. Six repair steps follow." },
];

const doors = [
  {
    href: "/workshop",
    title: "I repair cars",
    text: "Describe the problem by voice. Answer yes or no. Get the fault and the repair steps.",
  },
  {
    href: "/car",
    title: "I am in the car",
    text: "The car watches its own signals, warns in one line and measures checks for the mechanic.",
  },
  {
    href: "/owner",
    title: "I own a car",
    text: "Find out if it is safe to drive, what may be wrong and what it should cost.",
  },
  {
    href: "/fleet",
    title: "I run a fleet",
    text: "See the state of every car on one board, without tracking the people who drive.",
  },
  {
    href: "/console",
    title: "I look after the brand",
    text: "See which faults are rising, where, and which parts each region will need.",
  },
];

export default function Home() {
  return (
    <main className="flex flex-1 flex-col">
      <section className="mx-auto grid w-full max-w-6xl flex-1 items-center gap-10 px-5 py-12 sm:px-6 lg:grid-cols-[1.1fr_1fr] lg:gap-16 lg:py-20">
        <div>
          <h1 className="type-wide text-4xl sm:text-6xl">
            Say what the car is doing. Ustaad asks the right next check.
          </h1>
          <p className="mt-6 max-w-prose text-xl text-muted-foreground">
            A repair copilot for mechanics in India. It listens in 11 languages, narrows the fault
            down one check at a time, and learns from every job that is closed.
          </p>
        </div>
        <ol className="space-y-5">
          {job.map((line) => (
            <li
              key={line.en}
              className={
                line.who === "Ustaad" ? "border-l-4 border-dado pl-5" : "border-l-4 border-marigold pl-5"
              }
            >
              <p className="text-sm text-muted-foreground">{line.who}</p>
              <p lang={line.lang} className="text-xl font-semibold">
                {line.text}
              </p>
              <p className="text-muted-foreground">{line.en}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="bg-dado text-white">
        <ul className="mx-auto grid max-w-6xl divide-y divide-white/20 px-5 sm:px-6 md:grid-cols-2 md:divide-y-0 lg:grid-cols-5 lg:divide-x">
          {doors.map((d) => (
            <li key={d.href} className="md:px-4 lg:first:pl-0 lg:last:pr-0">
              <Link
                href={d.href}
                className="group flex h-full flex-col gap-2 rounded-md py-7 outline-none focus-visible:outline-2 focus-visible:outline-marigold md:py-10"
              >
                <span className="flex items-center justify-between gap-3 text-2xl font-bold lg:text-xl">
                  {d.title}
                  <ArrowRight
                    className="size-6 shrink-0 text-marigold transition-transform duration-200 group-hover:translate-x-1"
                    aria-hidden
                  />
                </span>
                <span className="text-lg text-white/85">{d.text}</span>
              </Link>
            </li>
          ))}
        </ul>
        <p className="mx-auto max-w-6xl px-5 pb-8 text-white/75 sm:px-6">
          This is a student prototype. It uses public fault code standards, general repair knowledge
          and synthetic job history. It is not a Renault product and has no Renault service data.
        </p>
      </section>
    </main>
  );
}
