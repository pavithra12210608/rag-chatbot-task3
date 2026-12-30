import type { ComponentPropsWithoutRef } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

/**
 * Renders model output as Markdown. Raw HTML in the answer is NOT rendered
 * (no rehype-raw plugin), so the model cannot inject markup into the page.
 */
export function MarkdownContent({ content }: { content: string }) {
  return (
    <div className="markdown text-sm leading-relaxed text-slate-800">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          p: (props) => <p className="my-2 first:mt-0 last:mb-0" {...props} />,
          ul: (props) => <ul className="my-2 list-disc space-y-1 pl-5" {...props} />,
          ol: (props) => <ol className="my-2 list-decimal space-y-1 pl-5" {...props} />,
          li: (props) => <li className="pl-1" {...props} />,
          h1: (props) => <h3 className="mt-4 text-base font-semibold text-slate-900" {...props} />,
          h2: (props) => <h3 className="mt-4 text-base font-semibold text-slate-900" {...props} />,
          h3: (props) => <h4 className="mt-3 font-semibold text-slate-900" {...props} />,
          a: (props) => (
            <a
              {...props}
              target="_blank"
              rel="noopener noreferrer nofollow"
              className="font-medium text-indigo-600 underline underline-offset-2 hover:text-indigo-700"
            />
          ),
          // Images are shown as links: the model should not trigger remote requests.
          img: ({ alt, src }: ComponentPropsWithoutRef<"img">) => (
            <a href={src} target="_blank" rel="noopener noreferrer nofollow" className="text-indigo-600 underline">
              {alt || src}
            </a>
          ),
          blockquote: (props) => (
            <blockquote className="my-2 border-l-4 border-slate-300 pl-3 text-slate-600" {...props} />
          ),
          pre: (props) => (
            <pre className="my-3 overflow-x-auto rounded-lg bg-slate-900 p-4 font-mono text-[13px] leading-6 text-slate-100" {...props} />
          ),
          code: (props) => (
            <code
              className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[0.85em] text-slate-800 [pre_&]:bg-transparent [pre_&]:p-0 [pre_&]:text-inherit"
              {...props}
            />
          ),
          table: (props) => (
            <div className="my-3 overflow-x-auto rounded-lg border border-slate-200">
              <table className="min-w-full divide-y divide-slate-200 text-left text-sm" {...props} />
            </div>
          ),
          th: (props) => <th className="bg-slate-50 px-3 py-2 font-semibold text-slate-700" {...props} />,
          td: (props) => <td className="border-t border-slate-100 px-3 py-2" {...props} />,
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
