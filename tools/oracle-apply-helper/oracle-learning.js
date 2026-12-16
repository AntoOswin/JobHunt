(() => {
  globalThis.oracleQuestionBlock = () => {
    if (!oracleJob(location.href)?.applying || !/\/apply\/section\/\d+\/?$/.test(location.pathname)) return;
    const title = applicationFields.unique(applicationFields.shown(".apply-flow-block__title")
      .filter(el => applicationFields.normalize(el.innerText) === "application questions"));
    return title?.closest(".apply-flow-block");
  };
  answerLearning.bind(() => ({
    root: oracleQuestionBlock(), employer: "oracle", section: "application questions",
  }));
})();
