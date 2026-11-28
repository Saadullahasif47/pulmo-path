# Reference outputs for the Bach 2003 port (Engine E verification, Master Plan Section 5.8 item 2).
#
# Runs NCI's own implementation, risk.bach.10 from the lcmodels R package, on the cases in
# bach_reference_cases.csv and writes bach_reference_outputs.csv. Commit that file: the test
# test_bach_matches_the_reference_outputs then checks the Python port to 4 decimal places.
#
# Run from this folder, in R 4.x (base R only, nothing to install):
#   Rscript bach_reference.R
#
# The function below is copied verbatim from marskar/lcmodels R/lcmodels.R (GPL-2). If you have
# the lcmodels package installed, lcmodels::risk.bach.10 may be used instead; the outputs must
# be identical.

risk.bach.10 <- function(data){
   bach.formula <- function(outcome){
      formula.string <- "female+
      asb+
      age+
      I(I((age-53.459001)^3)*I(age>53))+
      I(I((age-61.954825)^3)*I(age>61))+
      I(I((age-70.910335)^3)*I(age>70))+
      qtyears+
      I((qtyears)^3)+
      I(I((qtyears-0.50513347)^3)*I(qtyears>0))+
      I(I((qtyears-12.295688)^3)*I(qtyears>12))+
      smkyears+
      I(I((smkyears-27.6577)^3)*I(smkyears>27))+
      I(I((smkyears-40)^3)*I(smkyears>40))+
      I(I((smkyears-50.910335)^3)*I(smkyears>50))+
      cpd+
      I(I((cpd-15)^3)*I(cpd>15))+
      I(I((cpd-20.185718)^3)*I(cpd>20))+
      I(I((cpd-40)^3)*I(cpd>40))"
      formula(paste(outcome,"~",formula.string,collapse=""))
   }
   bach.coef <- c(intercept =-9.7960571,
                female =-0.05827261,
                asb =0.2153936,
                age=0.070322812,
                age2=-0.00009382122,
                age3=0.00018282661,
                age4=-0.000089005389,
                qtyears=-0.085684793,
                qtyears2=0.0065499693,
                qtyears3=-0.0068305845,
                qtyears4=0.00028061519,
                smkyears=0.11425297,
                smkyears1=-0.000080091477,
                smkyears2=0.00017069483,
                smkyears3=-0.000090603358,
                cpd =0.060818386,
                cpd1 =-0.00014652216,
                cpd2 =0.00018486938,
                cpd3 =-0.000038347226)
   bach.coef.mort <- c(Intercept=-7.2036219, female=-0.49042298, asb=0.06084611,
                       age=0.099168033, age1=6.2174577e-06, age2=-1.2115774e-05, age3=5.8983164e-06,
                       qtyears=-0.023358962, qtyears2=0.0019208669, qtyears3=-0.0020031611, qtyears4=8.2294194e-05,
                       smkyears=0.020041889, smkyears1=6.5443781e-06, smkyears2=-1.3947696e-05, smkyears3=7.4033175e-06,
                       cpd=0.015490665, cpd1=-1.737645e-05, cpd2=2.1924149e-05, cpd3=-4.5476985e-06)
  vars <- c("female","age","cpd","smkyears","qtyears","asb")
  var.not.in <- names(data)[!(names(data)%in%vars) & sapply(data, function(x) sum(is.na(x)))==0][1]
  P.lung <- matrix(0, nrow(data), ncol=10)
  P.death <- matrix(0, nrow(data), ncol=10)
  for(i in 1:10){
    rr.lung <- model.matrix(bach.formula(var.not.in), data)%*%bach.coef
    rr.death <- model.matrix(bach.formula(var.not.in), data)%*%bach.coef.mort
    P.lung[complete.cases(subset(data,select=vars)),i] <- .99629^exp(rr.lung)
    P.death[complete.cases(subset(data,select=vars)),i] <- 0.9917663^exp(rr.death)
    data$age <- ifelse(is.na(data$age),NA,data$age+1)
    data$smkyears <- ifelse(is.na(data$smkyears),NA,data$smkyears+ifelse(data$qtyears==0,1,0))
    data$qtyears <- ifelse(is.na(data$qtyears),NA,data$qtyears+ifelse(data$qtyears==0,0,1))
   }
   C.lung <- P.lung
   C.lung[,2:10] <- C.lung[,1:9]
   C.lung[,1] <- 1
   C.lung <- t(apply(C.lung, 1, cumprod))
   C.mort <- P.death
   C.mort[,2:10] <- C.mort[,1:9]
   C.mort[,1] <- 1
   C.mort <- t(apply(C.mort, 1, cumprod))
   ifelse(rowSums((1-P.lung)*P.death*C.lung*C.mort)==0,NA,rowSums((1-P.lung)*P.death*C.lung*C.mort))
}

cases <- read.csv("bach_reference_cases.csv")
cases$risk_10y <- risk.bach.10(cases)
write.csv(
  data.frame(id = cases$id, risk_10y = sprintf("%.12f", cases$risk_10y)),
  "bach_reference_outputs.csv",
  row.names = FALSE,
  quote = FALSE
)
cat("wrote bach_reference_outputs.csv with", nrow(cases), "rows;", R.version.string, "\n")
