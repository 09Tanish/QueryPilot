export default {
  output:"standalone",
  poweredByHeader:false,
  devIndicators:false,
  experimental:{cpus:2},
  async headers(){return [{source:"/:path*",headers:[
    {key:"X-Content-Type-Options",value:"nosniff"},
    {key:"Referrer-Policy",value:"no-referrer"},
    {key:"X-Frame-Options",value:"DENY"},
    {key:"Content-Security-Policy",value:"frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'"}
  ]}]}
}
