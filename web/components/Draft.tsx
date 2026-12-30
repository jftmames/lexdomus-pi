import React from "react";

// Todo texto propuesto es un borrador hasta que su titular lo firma.
export default function Draft({children}:{children:React.ReactNode}){
  return <div className="draft"><span className="draft-tag">Borrador sin firma</span><p className="proposal">{children}</p></div>;
}
