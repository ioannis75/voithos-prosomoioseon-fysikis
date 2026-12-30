/* Άνωση. Ορθογώνιο σώμα που κρέμεται από δυναμόμετρο. g = 10 N/kg, όπως στο βιβλίο. */
(function(root){const G=10;
const YLIKA={'Αλουμίνιο':2700,'Σίδηρος':7800,'Μόλυβδος':11300},YGRA={'Νερό':1000,'Λάδι':900,'Αλμυρό νερό':1030,'Οινόπνευμα':790};
/* V σε cm³, μέρος του σώματος μέσα στο υγρό από 0 ως 1. Επιστρέφει N. */
const varos=(rho,V)=>rho*V*1e-6*G,anosi=(rhoY,V,meros)=>rhoY*V*1e-6*meros*G,endeixi=(rho,rhoY,V,meros)=>varos(rho,V)-anosi(rhoY,V,meros);
const M={G,YLIKA,YGRA,varos,anosi,endeixi};if(typeof module!=='undefined')module.exports=M;else root.Anosi=M})(typeof window!=='undefined'?window:globalThis);
